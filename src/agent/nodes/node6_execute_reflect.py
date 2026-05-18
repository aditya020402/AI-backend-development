import asyncio
import yaml as yaml_lib
from src.agent.state import IncidentState
from src.services.airflow import trigger_master_dag
from src.services.reflection import run_reflection


async def node6_execute_and_reflect(state: IncidentState) -> dict:
    if not state.get("human_approved"):
        return {"status": "rejected"}

    final_yaml = state.get("final_yaml", "")
    human_inputs = state.get("human_inputs") or {}
    missing_params = state.get("missing_parameters") or []

    # Merge missing and suggested parameter values into the YAML plan steps
    suggested_params = state.get("suggested_parameters") or []
    if final_yaml and (human_inputs or missing_params or suggested_params):
        try:
            plan = yaml_lib.safe_load(final_yaml)
            steps_by_id = {step["task_id"]: step for step in plan.get("steps", [])}

            # Missing parameters: values must come from human_inputs
            for mp in missing_params:
                step = steps_by_id.get(mp["target_step"])
                value = human_inputs.get(mp["field_name"])
                if step is not None and value is not None:
                    step.setdefault("parameters", {})[mp["field_name"]] = value

            # Suggested parameters: user override takes priority, fall back to LLM suggestion
            for sp in suggested_params:
                step = steps_by_id.get(sp["target_step"])
                value = human_inputs.get(sp["field_name"]) or sp.get("suggested_value", "")
                if step is not None and value:
                    step.setdefault("parameters", {})[sp["field_name"]] = value

            final_yaml = yaml_lib.dump(plan, default_flow_style=False, sort_keys=False)
        except Exception:
            pass  # keep original YAML on parse failure

    airflow_run_id = await trigger_master_dag(final_yaml)
    asyncio.create_task(run_reflection({**state, "final_yaml": final_yaml}))

    return {
        "airflow_run_id": airflow_run_id,
        "final_yaml": final_yaml,
        "status": "executing",
    }
