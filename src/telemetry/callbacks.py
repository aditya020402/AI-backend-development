import time
from uuid import UUID
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult
from src.telemetry.metrics import LLM_NODE_LATENCY, LLM_TOKEN_USAGE


class PrometheusAgentCallbackHandler(BaseCallbackHandler):
    def __init__(self) -> None:
        super().__init__()
        self._active_runs: dict[UUID, tuple[float, str]] = {}

    # ── Plain LLM (text-completion models) ───────────────────────────────────

    def on_llm_start(
        self,
        serialized: dict,
        prompts: list[str],
        *,
        run_id: UUID,
        metadata: dict | None = None,
        **kwargs,
    ) -> None:
        agent_name = (metadata or {}).get("agent_name", "unknown_agent")
        self._active_runs[run_id] = (time.monotonic(), agent_name)

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs) -> None:
        self._record_end(run_id, response)

    # ── Chat models (ChatOpenAI, including with_structured_output) ────────────

    def on_chat_model_start(
        self,
        serialized: dict,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        metadata: dict | None = None,
        **kwargs,
    ) -> None:
        agent_name = (metadata or {}).get("agent_name", "unknown_agent")
        self._active_runs[run_id] = (time.monotonic(), agent_name)

    def on_chat_model_end(self, response: LLMResult, *, run_id: UUID, **kwargs) -> None:
        self._record_end(run_id, response)

    # ── Shared recording logic ────────────────────────────────────────────────

    def _record_end(self, run_id: UUID, response: LLMResult) -> None:
        start_data = self._active_runs.pop(run_id, None)
        if not start_data:
            return
        start_time, agent_name = start_data
        latency = time.monotonic() - start_time
        LLM_NODE_LATENCY.labels(agent_name=agent_name).observe(latency)

        # Token usage lives in different places depending on langchain-openai version
        usage: dict = {}
        if response.llm_output:
            usage = response.llm_output.get("token_usage") or {}

        # Fallback: newer versions store it in generation response_metadata
        if not usage and response.generations:
            for gen_list in response.generations:
                for gen in gen_list:
                    meta = getattr(gen, "response_metadata", None) or {}
                    if "token_usage" in meta:
                        usage = meta["token_usage"]
                        break
                    # OpenAI sometimes uses "usage" key
                    if "usage" in meta:
                        raw = meta["usage"]
                        usage = {
                            "prompt_tokens": raw.get("input_tokens", raw.get("prompt_tokens", 0)),
                            "completion_tokens": raw.get("output_tokens", raw.get("completion_tokens", 0)),
                        }
                        break

        if usage:
            LLM_TOKEN_USAGE.labels(agent_name=agent_name, token_type="input").inc(
                usage.get("prompt_tokens", 0)
            )
            LLM_TOKEN_USAGE.labels(agent_name=agent_name, token_type="output").inc(
                usage.get("completion_tokens", 0)
            )


# Module-level singleton shared across all nodes
prometheus_callback = PrometheusAgentCallbackHandler()
