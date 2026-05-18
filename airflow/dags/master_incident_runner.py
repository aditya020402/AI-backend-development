"""Master Incident Runner DAG.

Receives a completed, validated YAML execution plan from the SRE agent via
dag_run.conf['yaml_steps'] and executes each step sequentially using the
operator registry defined in airflow/operators/__init__.py.
"""
from __future__ import annotations

import sys
import os

# Make the operators package importable from the Airflow DAGs folder
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import yaml
from datetime import timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

from operators import OPERATOR_REGISTRY


def _dispatch_step(step: dict, **context) -> None:
    operator_name: str = step["operator"]
    task_id: str = step["task_id"]
    parameters: dict = step.get("parameters", {})

    impl = OPERATOR_REGISTRY.get(operator_name)
    if impl is None:
        raise ValueError(
            f"Operator '{operator_name}' is not in OPERATOR_REGISTRY.\n"
            f"Available operators: {sorted(OPERATOR_REGISTRY)}"
        )

    print(f"\n{'='*60}")
    print(f"Dispatching: {task_id}  →  {operator_name}")
    print(f"Parameters:  {parameters}")
    print(f"{'='*60}")
    impl(task_id=task_id, **parameters)


def execute_remediation_plan(**context) -> None:
    conf: dict = context["dag_run"].conf or {}
    yaml_steps: str = conf.get("yaml_steps", "")

    if not yaml_steps:
        raise ValueError(
            "dag_run.conf must contain 'yaml_steps' (a YAML string produced by the SRE agent)."
        )

    plan = yaml.safe_load(yaml_steps)
    steps: list[dict] = plan.get("steps", [])

    if not steps:
        raise ValueError("The YAML plan contains no steps.")

    print(f"\n[master_incident_runner] Executing {len(steps)} step(s)")
    for i, step in enumerate(steps, 1):
        print(f"\n--- Step {i}/{len(steps)}: {step.get('task_id')} ---")
        _dispatch_step(step, **context)

    print("\n[master_incident_runner] All steps completed ✓")


with DAG(
    dag_id="master_incident_runner",
    default_args={
        "owner": "sre-agent",
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
    },
    schedule_interval=None,
    start_date=days_ago(1),
    catchup=False,
    tags=["sre", "incident", "remediation"],
    description="Executes AI-generated SRE remediation plans delivered via dag_run.conf.",
) as dag:
    PythonOperator(
        task_id="execute_remediation_plan",
        python_callable=execute_remediation_plan,
        provide_context=True,
    )
