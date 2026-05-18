from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ParameterRequest(BaseModel):
    target_step: str = Field(description="The task_id where this parameter is required.")
    field_name: str = Field(description="The exact variable name needed.")
    prompt_message: str = Field(description="A clear question to display to the human operator.")


class SuggestedParameter(BaseModel):
    target_step: str = Field(description="The task_id where this parameter is used.")
    field_name: str = Field(description="The exact variable name in the operator.")
    suggested_value: str = Field(
        description="The value the LLM inferred from alert context and incident data. Must be a concrete value, not a placeholder."
    )
    prompt_message: str = Field(description="Short label shown to the operator, e.g. 'Log directory to clean'.")
    reasoning: str = Field(description="One sentence explaining why this value was chosen from the available context.")


class DagStep(BaseModel):
    task_id: str
    operator: str
    parameters: Dict = Field(default_factory=dict)
    depends_on: List[str] = Field(default_factory=list)


class IncidentDagSchema(BaseModel):
    step_by_step_reasoning: str = Field(
        description=(
            "Chain-of-thought before generating steps. Work through: "
            "(1) what the incident context reveals, "
            "(2) what the SRE strategy recommends, "
            "(3) which operators map to each required capability, "
            "(4) how reference patterns apply, "
            "(5) which past failures this plan avoids, "
            "(6) if human feedback was given — enumerate each requested change and confirm it is addressed."
        )
    )
    dag_id: str
    description: str
    steps: List[DagStep]
    is_destructive: bool = Field(
        description="True if any step uses a destructive operator (delete, drop, purge, terminate)."
    )
    missing_parameters: List[ParameterRequest] = Field(
        default_factory=list,
        description=(
            "Parameters that are truly unknown from all available context and MUST be supplied by "
            "the human operator before execution (e.g. passwords, IPs not mentioned in the alert)."
        ),
    )
    suggested_parameters: List[SuggestedParameter] = Field(
        default_factory=list,
        description=(
            "Parameters where the LLM has inferred a concrete value from the alert and incident "
            "context. The operator sees these pre-filled and can accept or override them. "
            "Use this for values like directory paths derived from service name, age thresholds "
            "inferred from the alert description, hostnames mentioned in the alert, etc."
        ),
    )


class ExtractedContext(BaseModel):
    service_name: Optional[str] = None
    hostname: Optional[str] = None
    error_code: Optional[str] = None
    error_message: str
    severity: Literal["critical", "high", "medium", "low"]
    impacted_systems: List[str]
    alert_type: str


class TechnicalRationale(BaseModel):
    analysis: str = Field(description="Markdown root-cause analysis.")
    strategy: str = Field(description="Step-by-step remediation strategy.")
    required_capabilities: List[str] = Field(
        description="Abstract operational capabilities needed (e.g. 'database_query', 'session_kill')."
    )
    risk_assessment: str = Field(description="Risk level and potential blast radius.")
