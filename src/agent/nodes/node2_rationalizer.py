import json
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from src.agent.schemas import TechnicalRationale
from src.agent.state import IncidentState
from src.config import settings
from src.telemetry.callbacks import prometheus_callback

_SYSTEM = """You are a Principal Site Reliability Engineer with 15 years of experience.
Given extracted incident context and relevant runbook articles, produce:
1. A thorough root-cause analysis (Markdown).
2. A step-by-step remediation strategy.
3. An abstract list of operational capabilities required (e.g. database_query, session_kill, disk_cleanup).
4. A risk assessment with blast radius.

Do NOT reference specific operators, tools, or code. Think at the conceptual level only.
Reason step-by-step before concluding."""


async def node2_rationalizer(state: IncidentState) -> dict:
    llm = ChatOpenAI(
        model=settings.openai_model, api_key=settings.openai_api_key
    ).with_structured_output(TechnicalRationale)

    context_str = json.dumps(state.get("extracted_context") or {}, indent=2)
    articles_str = "\n\n---\n\n".join(state.get("relevant_articles") or [])

    rationale: TechnicalRationale = await llm.ainvoke(
        [
            SystemMessage(content=_SYSTEM),
            HumanMessage(
                content=(
                    f"## Extracted Incident Context\n```json\n{context_str}\n```\n\n"
                    f"## Relevant Runbook Articles\n{articles_str}"
                )
            ),
        ],
        config={"callbacks": [prometheus_callback], "metadata": {"agent_name": "rationalizing_agent"}},
    )

    return {
        "technical_rationale": (
            f"## Analysis\n{rationale.analysis}\n\n"
            f"## Strategy\n{rationale.strategy}\n\n"
            f"## Risk\n{rationale.risk_assessment}"
        ),
        "required_capabilities": rationale.required_capabilities,
        "status": "rationale_complete",
    }
