import json
import yaml
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from src.agent.schemas import IncidentDagSchema, SuggestedParameter
from src.agent.state import IncidentState
from src.config import settings
from src.telemetry.callbacks import prometheus_callback
from src.telemetry.metrics import CORRECTION_LOOP_COUNTER

_SYSTEM = """You are a senior DevOps engineer compiling a YAML-based execution plan for Airflow.

THINKING PROTOCOL — before generating any steps you MUST reason through all of the following
and write that reasoning into the `step_by_step_reasoning` field:

1. INCIDENT ANALYSIS — What does the extracted context tell you? What is the root cause?
   Which systems are impacted and how severely?

2. STRATEGY ALIGNMENT — What does the SRE remediation strategy recommend? Which required
   capabilities must be covered by operators in the plan?

3. OPERATOR SELECTION — For each required capability, identify the best matching operator
   from the allowed list. Explain why it fits. If no operator covers a capability, note it.

4. PATTERN ADAPTATION — Scan the reference patterns. If a pattern closely matches this
   incident type, state which one and how you are adapting it. If none match, say so.

5. FAILURE AVOIDANCE — List each past failure explicitly and state how this plan avoids it.

6. HUMAN FEEDBACK (if present) — If the operator provided feedback on a prior plan, enumerate
   every requested change and confirm exactly how it is addressed in the new plan. Do not
   silently ignore any part of the feedback.

Only after completing all six reasoning steps should you produce the dag_id, steps, and flags.

PARAMETER RULES — critical distinction:
• `missing_parameters`: use ONLY when a value is truly unknowable from the alert, runbooks,
  or operator data (e.g. a DB password, a private hostname not in the alert, a threshold that
  requires human judgement with no context clues). Keep this list SHORT — blocking on avoidable
  unknowns wastes operator time.
• `suggested_parameters`: use whenever you can infer a concrete, reasonable value from the
  available context (e.g. log directory from service=nginx → /var/log/nginx, min_age_days=7
  inferred from "logs older than a week", hostname from the alert's extracted_context). Put these
  in suggested_parameters so the operator sees your reasoning and can override if wrong. The
  operator sees your `reasoning` field next to the input.
  Do NOT put the same field in both lists.

STRICT RULES:
1. Use ONLY operators listed in `allowed_operators`. Do not invent operators.
2. `dag_id` must be snake_case.
3. Set `is_destructive=true` if ANY step uses a destructive operator (delete, drop, purge, kill).
4. Output exactly the required JSON schema — no extra fields outside the schema."""


def _build_user_prompt(state: IncidentState) -> str:
    # ── Node 1 outputs ────────────────────────────────────────────────────────
    context = json.dumps(state.get("extracted_context") or {}, indent=2)
    articles = "\n\n---\n\n".join(state.get("relevant_articles") or []) or "(none retrieved)"

    # ── Node 2 outputs ────────────────────────────────────────────────────────
    rationale = state.get("technical_rationale") or "(not available)"
    capabilities = state.get("required_capabilities") or []
    capabilities_str = ", ".join(capabilities) if capabilities else "(none specified)"

    # ── Node 3 outputs ────────────────────────────────────────────────────────
    operators = json.dumps(state.get("allowed_operators") or [], indent=2)

    raw_patterns = state.get("few_shot_patterns") or []
    patterns = "\n\n---\n\n".join(
        f"Pattern: {p.get('pattern_name', '')} ({p.get('alert_type', '')})\n"
        f"Description: {p.get('description', '')}\n\n"
        f"{p.get('yaml_blueprint', '')}"
        if isinstance(p, dict) else str(p)
        for p in raw_patterns
    ) or "(no reference patterns found)"

    raw_lessons = state.get("past_failures_to_avoid") or []
    lessons = "\n".join(
        f"- [{l.get('incident_type', '')}] {l.get('failure_mode', '')} → {l.get('corrective_action', '')}"
        if isinstance(l, dict) else f"- {l}"
        for l in raw_lessons
    ) or "(no past failures on record)"

    # ── Human feedback block (loopback from human gate) ───────────────────────
    feedback_block = ""
    human_feedback = state.get("human_feedback") or ""
    if human_feedback:
        current_yaml = state.get("final_yaml") or ""
        feedback_block = (
            f"\n\n## HUMAN OPERATOR FEEDBACK\n"
            f"The operator reviewed your previous plan and requested changes:\n\n"
            f"```\n{human_feedback}\n```\n\n"
            f"Current plan being revised:\n"
            f"```yaml\n{current_yaml}\n```\n\n"
            f"You MUST address every point in the feedback. In step_by_step_reasoning, "
            f"explicitly list each requested change and confirm how it is incorporated."
        )

    # ── Validation correction block (automatic retry) ─────────────────────────
    correction_block = ""
    if state.get("validation_error"):
        correction_block = (
            f"\n\n## CORRECTION REQUIRED\n"
            f"Your previous output failed validation:\n"
            f"```\n{state['validation_error']}\n```\n"
            f"This is attempt {state.get('correction_attempts', 1)} of {settings.max_correction_attempts}. "
            "Fix the exact error and resubmit."
        )

    return (
        f"## 1. Incident Context (from Triage & Research agent)\n```json\n{context}\n```\n\n"
        f"## 2. Knowledge Base Articles\n{articles}\n\n"
        f"## 3. SRE Remediation Strategy (from Rationalizer agent)\n{rationale}\n\n"
        f"## 4. Required Capabilities\n{capabilities_str}\n\n"
        f"## 5. Allowed Operators (from Operator Matcher agent)\n```json\n{operators}\n```\n\n"
        f"## 6. Reference Patterns\n{patterns}\n\n"
        f"## 7. Past Failures to Avoid\n{lessons}"
        f"{feedback_block}"
        f"{correction_block}"
    )


async def node4_dag_generator(state: IncidentState) -> dict:
    if state.get("correction_attempts", 0) > 0:
        CORRECTION_LOOP_COUNTER.inc()

    llm = ChatOpenAI(
        model=settings.openai_model, api_key=settings.openai_api_key
    ).with_structured_output(IncidentDagSchema, method="function_calling")

    try:
        dag: IncidentDagSchema = await llm.ainvoke(
            [SystemMessage(content=_SYSTEM), HumanMessage(content=_build_user_prompt(state))],
            config={"callbacks": [prometheus_callback], "metadata": {"agent_name": "dag_generator"}},
        )

        # Guard: every step must reference an operator from the allowed list
        allowed_names = {op["operator_name"] for op in (state.get("allowed_operators") or [])}
        invalid = [step.operator for step in dag.steps if step.operator not in allowed_names]
        if invalid:
            raise ValueError(
                f"Steps reference operators not in allowed_operators: {invalid}. "
                "Use only the operators from the provided list."
            )

        final_yaml = yaml.dump(dag.model_dump(), default_flow_style=False, sort_keys=False)

        return {
            "generated_dag_json": dag.model_dump(),
            "final_yaml": final_yaml,
            "is_destructive": dag.is_destructive,
            "missing_parameters": [p.model_dump() for p in dag.missing_parameters],
            "suggested_parameters": [p.model_dump() for p in dag.suggested_parameters],
            "validation_error": None,
            "status": "dag_generated",
        }

    except Exception as exc:
        return {
            "validation_error": str(exc),
            "correction_attempts": state.get("correction_attempts", 0) + 1,
            "generated_dag_json": None,
            "status": "generation_failed",
        }
