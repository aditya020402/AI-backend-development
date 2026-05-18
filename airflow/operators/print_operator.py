"""OrgPrintOperator — emits a structured log message during a remediation run.

Parameters
----------
task_id : str
    Unique task identifier passed by the DAG dispatcher.
message : str
    The text to log.
level : str
    Logging level: DEBUG | INFO | WARNING | ERROR  (default: INFO).
context : dict, optional
    Additional key-value metadata appended to the log line.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("sre.operators.print")


def org_print_operator(
    task_id: str,
    message: str,
    level: str = "INFO",
    context: dict | None = None,
    **_kwargs,
) -> None:
    level = level.upper()
    log_fn = getattr(logger, level.lower(), logger.info)

    extras = ""
    if context:
        extras = " | " + " ".join(f"{k}={v}" for k, v in context.items())

    log_fn("[%s] %s%s", task_id, message, extras)
    # Also print so Airflow task logs capture it
    print(f"[{level}] [{task_id}] {message}{extras}")
