from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from src.agent.schemas import ExtractedContext
from src.agent.state import IncidentState
from src.config import settings
from src.services.rag import search_knowledge_base
from src.telemetry.callbacks import prometheus_callback

_SYSTEM = (
    "You are an expert SRE alert parser. Extract structured context from the raw alert. "
    "Identify the service, hostname, error type, severity, and all impacted systems."
)


async def node1_triage_research(state: IncidentState) -> dict:
    llm = ChatOpenAI(
        model=settings.openai_model, api_key=settings.openai_api_key
    ).with_structured_output(ExtractedContext)

    extracted: ExtractedContext = await llm.ainvoke(
        [SystemMessage(content=_SYSTEM), HumanMessage(content=f"Parse this alert:\n\n{state['raw_alert']}")],
        config={"callbacks": [prometheus_callback], "metadata": {"agent_name": "triage_research_agent"}},
    )

    rag_query = (
        f"{extracted.alert_type} {extracted.error_message} "
        f"{' '.join(extracted.impacted_systems)}"
    )
    articles = await search_knowledge_base(rag_query, limit=5)

    return {
        "extracted_context": extracted.model_dump(),
        "relevant_articles": articles,
        "status": "triage_complete",
    }
