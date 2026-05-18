from typing import Optional, TypedDict


class IncidentState(TypedDict):
    raw_alert: str
    thread_id: str
    # Node 1
    extracted_context: Optional[dict]
    relevant_articles: Optional[list[str]]
    # Node 2
    technical_rationale: Optional[str]
    required_capabilities: Optional[list[str]]
    # Node 3
    allowed_operators: Optional[list[dict]]
    few_shot_patterns: Optional[list[str]]
    past_failures_to_avoid: Optional[list[str]]
    # Node 4
    generated_dag_json: Optional[dict]
    final_yaml: Optional[str]
    is_destructive: Optional[bool]
    missing_parameters: Optional[list[dict]]
    suggested_parameters: Optional[list[dict]]
    correction_attempts: int
    validation_error: Optional[str]
    # Node 5
    human_inputs: Optional[dict]
    human_approved: Optional[bool]
    human_feedback: Optional[str]
    # Execution
    airflow_run_id: Optional[str]
    status: str
