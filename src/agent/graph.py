from typing import Literal
from langgraph.graph import END, START, StateGraph
from src.agent.nodes.node1_triage import node1_triage_research
from src.agent.nodes.node2_rationalizer import node2_rationalizer
from src.agent.nodes.node3_matcher import node3_operator_matcher
from src.agent.nodes.node4_generator import node4_dag_generator
from src.agent.nodes.node5_human_gate import node5_human_gate
from src.agent.nodes.node6_execute_reflect import node6_execute_and_reflect
from src.agent.state import IncidentState
from src.config import settings


def _route_after_generator(
    state: IncidentState,
) -> Literal["human_gate", "dag_generator", "__end__"]:
    if state.get("validation_error") is None:
        return "human_gate"
    if (state.get("correction_attempts") or 0) < settings.max_correction_attempts:
        return "dag_generator"
    return "__end__"


def _route_after_human_gate(
    state: IncidentState,
) -> Literal["dag_generator", "execute_and_reflect", "__end__"]:
    if state.get("human_feedback"):
        # Operator requested changes — loop back to regenerate with feedback
        return "dag_generator"
    if state.get("human_approved"):
        return "execute_and_reflect"
    return "__end__"


def build_graph() -> StateGraph:
    builder = StateGraph(IncidentState)

    builder.add_node("triage_research", node1_triage_research)
    builder.add_node("rationalizer", node2_rationalizer)
    builder.add_node("operator_matcher", node3_operator_matcher)
    builder.add_node("dag_generator", node4_dag_generator)
    builder.add_node("human_gate", node5_human_gate)
    builder.add_node("execute_and_reflect", node6_execute_and_reflect)

    builder.add_edge(START, "triage_research")
    builder.add_edge("triage_research", "rationalizer")
    builder.add_edge("rationalizer", "operator_matcher")
    builder.add_edge("operator_matcher", "dag_generator")
    builder.add_conditional_edges(
        "dag_generator",
        _route_after_generator,
        {
            "human_gate": "human_gate",
            "dag_generator": "dag_generator",
            "__end__": END,
        },
    )
    builder.add_conditional_edges(
        "human_gate",
        _route_after_human_gate,
        {
            "dag_generator": "dag_generator",
            "execute_and_reflect": "execute_and_reflect",
            "__end__": END,
        },
    )
    builder.add_edge("execute_and_reflect", END)

    return builder


# Uncompiled builder — compiled at startup once the checkpointer is ready
_graph_builder = build_graph()
