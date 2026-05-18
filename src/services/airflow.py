import httpx
from src.config import settings


async def trigger_master_dag(yaml_steps: str) -> str:
    """POST to the Airflow REST API and return the dag_run_id."""
    async with httpx.AsyncClient(
        base_url=settings.airflow_base_url,
        auth=(settings.airflow_username, settings.airflow_password),
        timeout=30.0,
    ) as client:
        # Ensure the DAG is unpaused before triggering (new DAGs start paused)
        await client.patch(
            f"/api/v1/dags/{settings.airflow_master_dag_id}",
            json={"is_paused": False},
        )
        resp = await client.post(
            f"/api/v1/dags/{settings.airflow_master_dag_id}/dagRuns",
            json={"conf": {"yaml_steps": yaml_steps}},
        )
        resp.raise_for_status()
        return resp.json()["dag_run_id"]
