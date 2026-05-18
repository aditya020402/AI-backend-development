from prometheus_client import Counter, Histogram

LLM_TOKEN_USAGE = Counter(
    "langgraph_agent_tokens_total",
    "Total input and output tokens consumed by sub-agents",
    ["agent_name", "token_type"],
)

LLM_NODE_LATENCY = Histogram(
    "langgraph_agent_latency_seconds",
    "Time taken for the LLM to respond at each agent node",
    ["agent_name"],
    buckets=(0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0),
)

INCIDENT_COUNTER = Counter(
    "sre_incidents_total",
    "Total incidents processed by the remediation system",
    ["status"],
)

CORRECTION_LOOP_COUNTER = Counter(
    "dag_generator_correction_attempts_total",
    "Number of self-correction loops triggered by the DAG generator",
)
