from datetime import datetime
from openai import AsyncOpenAI
from sqlalchemy import text
from src.config import settings
from src.db.connection import async_session_factory

_openai = AsyncOpenAI(api_key=settings.openai_api_key)


async def _embed(content: str) -> list[float]:
    resp = await _openai.embeddings.create(input=content, model=settings.embedding_model)
    return resp.data[0].embedding


def _vec(embedding: list[float]) -> str:
    return "[" + ",".join(str(v) for v in embedding) + "]"


async def run_reflection(state: dict) -> None:
    """
    After a completed incident run:
    1. Extract a reusable lesson and persist to lessons_learned.
    2. If the run was human-approved, also save the YAML as a new incident_pattern
       so future agents can use it as a reference.
    """
    try:
        raw_alert = state.get("raw_alert", "")
        final_yaml = state.get("final_yaml", "") or ""
        human_approved = state.get("human_approved", False)
        alert_type = (state.get("extracted_context") or {}).get("alert_type", "unknown")

        # ── 1. Generate lesson + pattern metadata via LLM ────────────────────
        prompt = (
            "Analyze this SRE incident remediation run and extract a reusable lesson.\n\n"
            f"Original Alert: {raw_alert}\n"
            f"Alert Type: {alert_type}\n"
            f"Validation Errors: {state.get('validation_error', 'None')}\n"
            f"Correction Attempts: {state.get('correction_attempts', 0)}\n"
            f"Human Approved: {human_approved}\n"
            f"Human Inputs Supplied: {state.get('human_inputs', {})}\n"
            f"Final DAG YAML:\n{final_yaml}\n\n"
            "Return a JSON object with these keys:\n"
            "  incident_type: short category label (e.g. 'High CPU', 'Disk Full')\n"
            "  failure_mode: what went wrong or what was incomplete in this run\n"
            "  corrective_action: how to avoid this failure in future runs\n"
            "  pattern_name: snake_case identifier for this remediation pattern\n"
            "  pattern_description: one-sentence description of what this YAML plan does"
        )

        response = await _openai.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )

        import json
        meta = json.loads(response.choices[0].message.content)
        incident_type = meta.get("incident_type", "unknown")
        failure_mode = meta.get("failure_mode", "")
        corrective_action = meta.get("corrective_action", "")
        pattern_name = meta.get("pattern_name", incident_type.lower().replace(" ", "_"))
        pattern_description = meta.get("pattern_description", "")

        # ── 2. Save lesson to lessons_learned ────────────────────────────────
        lesson_text = f"{incident_type} {failure_mode} {corrective_action}"
        lesson_embedding = await _embed(lesson_text)

        async with async_session_factory() as session:
            await session.execute(
                text(
                    "INSERT INTO lessons_learned "
                    "  (incident_type, failure_mode, corrective_action, embedding, created_at) "
                    "VALUES "
                    "  (:incident_type, :failure_mode, :corrective_action, "
                    "   CAST(:embedding AS vector), :created_at)"
                ),
                {
                    "incident_type": incident_type,
                    "failure_mode": failure_mode,
                    "corrective_action": corrective_action,
                    "embedding": _vec(lesson_embedding),
                    "created_at": datetime.utcnow(),
                },
            )
            await session.commit()

        # ── 3. Save approved YAML as a reusable incident_pattern ─────────────
        if human_approved and final_yaml.strip():
            pattern_text = f"{pattern_name} {alert_type} {pattern_description} {final_yaml}"
            pattern_embedding = await _embed(pattern_text)

            async with async_session_factory() as session:
                await session.execute(
                    text(
                        "INSERT INTO incident_patterns "
                        "  (pattern_name, alert_type, yaml_blueprint, description, embedding) "
                        "VALUES "
                        "  (:pattern_name, :alert_type, :yaml_blueprint, :description, "
                        "   CAST(:embedding AS vector))"
                    ),
                    {
                        "pattern_name": pattern_name,
                        "alert_type": alert_type,
                        "yaml_blueprint": final_yaml,
                        "description": pattern_description,
                        "embedding": _vec(pattern_embedding),
                    },
                )
                await session.commit()

    except Exception as exc:  # noqa: BLE001
        print(f"[reflection] non-fatal error: {exc}")
