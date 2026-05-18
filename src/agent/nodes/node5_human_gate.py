from langgraph.types import interrupt
from src.agent.state import IncidentState


async def node5_human_gate(state: IncidentState) -> dict:
    """Freeze graph execution and surface the plan to the human operator.

    Three outcomes from the resume command:
    - approved=True           → proceed to execute_and_reflect
    - approved=False + feedback → loop back to dag_generator with feedback
    - approved=False (no feedback) → reject and end
    """
    human_response: dict = interrupt(
        {
            "action": "review_and_approve",
            "final_yaml": state.get("final_yaml"),
            "is_destructive": state.get("is_destructive", False),
            "missing_parameters": state.get("missing_parameters", []),
        }
    )

    approved: bool = human_response.get("approved", False)
    feedback: str = (human_response.get("feedback") or "").strip()

    if feedback and not approved:
        # Operator wants changes — loop back to dag_generator
        return {
            "human_feedback": feedback,
            "human_approved": False,
            "human_inputs": {},
            "validation_error": None,
            "correction_attempts": 0,   # reset auto-retry counter
            "status": "feedback_requested",
        }

    # Approve or hard reject — clear any prior feedback so the router doesn't loop
    return {
        "human_feedback": None,
        "human_inputs": human_response.get("parameters", {}),
        "human_approved": approved,
        "status": "human_approved" if approved else "human_rejected",
    }
