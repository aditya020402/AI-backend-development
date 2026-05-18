from typing import Any
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool
from src.agent.graph import _graph_builder
from src.config import settings

_pool: AsyncConnectionPool | None = None
_compiled_graph: Any = None


async def startup() -> None:
    global _pool, _compiled_graph
    _pool = AsyncConnectionPool(
        conninfo=settings.postgres_uri,
        open=False,
        max_size=20,
        # CREATE INDEX CONCURRENTLY (used by checkpointer.setup) cannot run
        # inside a transaction block — autocommit required for the entire pool.
        kwargs={"autocommit": True, "prepare_threshold": 0},
    )
    await _pool.open()
    checkpointer = AsyncPostgresSaver(_pool)
    await checkpointer.setup()
    _compiled_graph = _graph_builder.compile(checkpointer=checkpointer)


async def shutdown() -> None:
    if _pool:
        await _pool.close()


def get_graph() -> Any:
    return _compiled_graph
