from openai import AsyncOpenAI
from sqlalchemy import text
from src.config import settings
from src.db.connection import async_session_factory

_openai = AsyncOpenAI(api_key=settings.openai_api_key)


async def _embed(query: str) -> list[float]:
    resp = await _openai.embeddings.create(input=query, model=settings.embedding_model)
    return resp.data[0].embedding


def _vec_literal(vec: list[float]) -> str:
    """Format a Python float list as a pgvector literal for SQLAlchemy text()."""
    return "[" + ",".join(str(v) for v in vec) + "]"


async def search_knowledge_base(query: str, limit: int = 5) -> list[str]:
    vec = _vec_literal(await _embed(query))
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT title, content "
                    "FROM troubleshooting_knowledge_base "
                    "ORDER BY embedding <=> CAST(:vec AS vector) "
                    "LIMIT :limit"
                ),
                {"vec": vec, "limit": limit},
            )
        ).fetchall()
    return [f"## {r.title}\n{r.content}" for r in rows]


async def search_operator_registry(capabilities: list[str], limit: int = 10) -> list[dict]:
    vec = _vec_literal(await _embed(" ".join(capabilities)))
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT operator_name, operator_class, capabilities, "
                    "       parameters_schema, is_destructive, description "
                    "FROM operator_registry "
                    "ORDER BY embedding <=> CAST(:vec AS vector) "
                    "LIMIT :limit"
                ),
                {"vec": vec, "limit": limit},
            )
        ).fetchall()
    return [
        {
            "operator_name": r.operator_name,
            "operator_class": r.operator_class,
            "capabilities": r.capabilities,
            "parameters_schema": r.parameters_schema,
            "is_destructive": r.is_destructive,
            "description": r.description,
        }
        for r in rows
    ]


async def search_incident_patterns(rationale: str, limit: int = 2) -> list[dict]:
    """Returns structured pattern dicts including name, type, YAML, and description."""
    vec = _vec_literal(await _embed(rationale))
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT pattern_name, alert_type, yaml_blueprint, description "
                    "FROM incident_patterns "
                    "ORDER BY embedding <=> CAST(:vec AS vector) "
                    "LIMIT :limit"
                ),
                {"vec": vec, "limit": limit},
            )
        ).fetchall()
    return [
        {
            "pattern_name": r.pattern_name,
            "alert_type": r.alert_type,
            "yaml_blueprint": r.yaml_blueprint,
            "description": r.description or "",
        }
        for r in rows
    ]


async def search_lessons_learned(rationale: str, limit: int = 3) -> list[dict]:
    """Returns structured lesson dicts with incident type, failure mode, and corrective action."""
    vec = _vec_literal(await _embed(rationale))
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT incident_type, failure_mode, corrective_action "
                    "FROM lessons_learned "
                    "ORDER BY embedding <=> CAST(:vec AS vector) "
                    "LIMIT :limit"
                ),
                {"vec": vec, "limit": limit},
            )
        ).fetchall()
    return [
        {
            "incident_type": r.incident_type,
            "failure_mode": r.failure_mode,
            "corrective_action": r.corrective_action,
        }
        for r in rows
    ]
