import asyncio
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langgraph.errors import GraphInterrupt
from langgraph.types import Command
from pydantic import BaseModel
from src.api.dependencies import get_graph
from src.agent.state import IncidentState
from src.telemetry.metrics import INCIDENT_COUNTER

router = APIRouter(prefix="/api/incidents", tags=["incidents"])

NODE_NAMES = {
    "triage_research",
    "rationalizer",
    "operator_matcher",
    "dag_generator",
    "human_gate",
    "execute_and_reflect",
}

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "Access-Control-Allow-Origin": "*",
}


class TriggerPayload(BaseModel):
    alert_text: str


class ResumePayload(BaseModel):
    approved: bool
    parameter_values: dict = {}
    feedback: str | None = None


def _blank_state(raw_alert: str, thread_id: str) -> IncidentState:
    return IncidentState(
        raw_alert=raw_alert,
        thread_id=thread_id,
        extracted_context=None,
        relevant_articles=None,
        technical_rationale=None,
        required_capabilities=None,
        allowed_operators=None,
        few_shot_patterns=None,
        past_failures_to_avoid=None,
        generated_dag_json=None,
        final_yaml=None,
        is_destructive=None,
        missing_parameters=None,
        correction_attempts=0,
        validation_error=None,
        human_inputs=None,
        human_approved=None,
        airflow_run_id=None,
        status="initiated",
    )


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _node_summary(node_name: str, output: dict) -> dict:
    """Distill a node's raw state-update dict into a display-friendly payload."""
    if node_name == "triage_research":
        ctx = output.get("extracted_context") or {}
        raw_articles = output.get("relevant_articles") or []
        article_titles = []
        for a in raw_articles:
            first_line = (a.split("\n")[0] if a else "").strip()
            title = first_line[3:].strip() if first_line.startswith("## ") else first_line
            if title:
                article_titles.append(title)
        return {
            "severity": ctx.get("severity", "unknown"),
            "service": ctx.get("service_name") or "unknown",
            "hostname": ctx.get("hostname") or "unknown",
            "alert_type": ctx.get("alert_type") or "unknown",
            "impacted": ctx.get("impacted_systems") or [],
            "error_message": ctx.get("error_message") or "",
            "articles_found": len(raw_articles),
            "articles": article_titles,
        }
    if node_name == "rationalizer":
        return {
            "rationale": output.get("technical_rationale") or "",
            "capabilities": output.get("required_capabilities") or [],
        }
    if node_name == "operator_matcher":
        ops = output.get("allowed_operators") or []
        raw_patterns = output.get("few_shot_patterns") or []
        raw_lessons = output.get("past_failures_to_avoid") or []
        return {
            "operators": [op["operator_name"] for op in ops],
            "patterns": [
                {
                    "name": p.get("pattern_name", "") if isinstance(p, dict) else "",
                    "alert_type": p.get("alert_type", "") if isinstance(p, dict) else "",
                    "description": p.get("description", "") if isinstance(p, dict) else "",
                    "yaml": (p.get("yaml_blueprint", "") if isinstance(p, dict) else str(p))[:600],
                }
                for p in raw_patterns
            ],
            "lessons": [
                {
                    "type": l.get("incident_type", "") if isinstance(l, dict) else "",
                    "failure": l.get("failure_mode", "") if isinstance(l, dict) else str(l),
                    "fix": l.get("corrective_action", "") if isinstance(l, dict) else "",
                }
                for l in raw_lessons
            ],
        }
    if node_name == "dag_generator":
        return {
            "yaml": output.get("final_yaml") or "",
            "is_destructive": output.get("is_destructive", False),
            "missing_count": len(output.get("missing_parameters") or []),
            "suggested_count": len(output.get("suggested_parameters") or []),
            "validation_error": output.get("validation_error") or "",
        }
    if node_name == "human_gate":
        return {"approved": output.get("human_approved", False)}
    if node_name == "execute_and_reflect":
        return {
            "airflow_run_id": output.get("airflow_run_id") or "",
            "final_yaml": output.get("final_yaml") or "",
        }
    return {}


async def _stream_graph(graph, input_, config: dict):
    """
    Stream SSE events from LangGraph.

    Uses astream_events to emit node_start before each node and node_complete
    after. GraphInterrupt (raised by interrupt() inside human_gate) is caught
    explicitly so it never reaches the generic handler — we then check aget_state
    to decide whether to emit human_gate or complete.
    """
    try:
        async for event in graph.astream_events(input_, config, version="v2"):
            kind = event["event"]
            meta = event.get("metadata", {})
            node_name = meta.get("langgraph_node", "")

            # Only care about top-level node chains, not sub-chains (LLM calls etc.)
            if node_name not in NODE_NAMES or event.get("name") != node_name:
                continue

            if kind == "on_chain_start":
                yield _sse({"event": "node_start", "node": node_name})
                await asyncio.sleep(0)

            elif kind == "on_chain_end":
                output = event.get("data", {}).get("output", {}) or {}
                yield _sse(
                    {
                        "event": "node_complete",
                        "node": node_name,
                        "status": output.get("status", ""),
                        "correction_attempts": output.get("correction_attempts", 0),
                        "output": _node_summary(node_name, output),
                    }
                )
                await asyncio.sleep(0)

    except GraphInterrupt:
        pass  # Expected — graph paused at interrupt(); fall through to state check

    except Exception as exc:
        yield _sse({"event": "error", "message": str(exc)})
        return

    # After stream ends (normally or via GraphInterrupt) — determine outcome
    try:
        snapshot = await graph.aget_state(config)
        values = snapshot.values or {}

        if snapshot.next:
            yield _sse(
                {
                    "event": "human_gate",
                    "thread_id": config["configurable"]["thread_id"],
                    "final_yaml": values.get("final_yaml", ""),
                    "is_destructive": values.get("is_destructive", False),
                    "missing_parameters": values.get("missing_parameters", []),
                    "suggested_parameters": values.get("suggested_parameters", []),
                }
            )
            INCIDENT_COUNTER.labels(status="awaiting_human").inc()
        else:
            yield _sse(
                {
                    "event": "complete",
                    "status": values.get("status", ""),
                    "airflow_run_id": values.get("airflow_run_id", ""),
                }
            )
            INCIDENT_COUNTER.labels(status=values.get("status", "complete")).inc()

    except Exception as exc:
        yield _sse({"event": "error", "message": f"State check failed: {exc}"})


# ── SSE endpoints ────────────────────────────────────────────────────────────

@router.post("/stream")
async def stream_incident(payload: TriggerPayload, graph=Depends(get_graph)):
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    async def generator():
        yield _sse({"event": "started", "thread_id": thread_id})
        async for chunk in _stream_graph(graph, _blank_state(payload.alert_text, thread_id), config):
            yield chunk

    return StreamingResponse(generator(), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/{thread_id}/resume/stream")
async def resume_stream(thread_id: str, payload: ResumePayload, graph=Depends(get_graph)):
    config = {"configurable": {"thread_id": thread_id}}
    command = Command(
        resume={
            "approved": payload.approved,
            "parameters": payload.parameter_values,
            "feedback": payload.feedback or "",
        }
    )

    async def generator():
        yield _sse({"event": "resuming"})
        async for chunk in _stream_graph(graph, command, config):
            yield chunk

    return StreamingResponse(generator(), media_type="text/event-stream", headers=SSE_HEADERS)


# ── REST fallbacks (kept for curl/debug) ─────────────────────────────────────

@router.post("")
async def trigger_incident(payload: TriggerPayload, graph=Depends(get_graph)):
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    result = await graph.ainvoke(_blank_state(payload.alert_text, thread_id), config=config)
    snapshot = await graph.aget_state(config)
    interrupted = bool(snapshot.next)
    interrupt_payload = None
    if interrupted and snapshot.tasks and snapshot.tasks[0].interrupts:
        interrupt_payload = snapshot.tasks[0].interrupts[0].value
    INCIDENT_COUNTER.labels(status="paused" if interrupted else result.get("status", "unknown")).inc()
    return {"thread_id": thread_id, "status": result.get("status"), "interrupted": interrupted, "interrupt_payload": interrupt_payload}


@router.get("/{thread_id}/review")
async def get_incident_review(thread_id: str, graph=Depends(get_graph)):
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        raise HTTPException(status_code=404, detail="Incident not found")
    values = snapshot.values
    return {"thread_id": thread_id, "status": values.get("status"), "final_yaml": values.get("final_yaml"), "is_destructive": values.get("is_destructive"), "missing_parameters": values.get("missing_parameters", []), "next_step": list(snapshot.next)}


@router.post("/{thread_id}/resume")
async def resume_incident(thread_id: str, payload: ResumePayload, graph=Depends(get_graph)):
    config = {"configurable": {"thread_id": thread_id}}
    result = await graph.ainvoke(Command(resume={"approved": payload.approved, "parameters": payload.parameter_values, "feedback": payload.feedback or ""}), config=config)
    INCIDENT_COUNTER.labels(status=result.get("status", "unknown")).inc()
    return {"thread_id": thread_id, "status": result.get("status"), "airflow_run_id": result.get("airflow_run_id")}
