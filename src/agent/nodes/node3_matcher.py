import asyncio
from src.agent.state import IncidentState
from src.services.rag import (
    search_incident_patterns,
    search_lessons_learned,
    search_operator_registry,
)


async def node3_operator_matcher(state: IncidentState) -> dict:
    capabilities = state.get("required_capabilities") or []
    rationale = state.get("technical_rationale") or ""

    operators, patterns, lessons = await asyncio.gather(
        search_operator_registry(capabilities, limit=10),
        search_incident_patterns(rationale, limit=2),
        search_lessons_learned(rationale, limit=3),
    )

    return {
        "allowed_operators": operators,
        "few_shot_patterns": patterns,
        "past_failures_to_avoid": lessons,
        "status": "matching_complete",
    }
