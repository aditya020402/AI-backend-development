"""OrgDbQueryOperator — executes a SQL statement and optionally returns rows.

Parameters
----------
task_id : str
query : str           The SQL to execute.
database_url : str    libpq connection URI.  Falls back to env var DATABASE_URL.
fetch_results : bool  Print and return rows.  Default True.
row_limit : int       Safety cap on rows printed.  Default 100.
dry_run : bool        Parse and explain-plan only.  Default False.
"""
from __future__ import annotations

import logging
import os

logger = logging.getLogger("sre.operators.db_query")


def org_db_query_operator(
    task_id: str,
    query: str,
    database_url: str | None = None,
    fetch_results: bool = True,
    row_limit: int = 100,
    dry_run: bool = False,
    **_kwargs,
) -> list[dict] | None:
    url = database_url or os.getenv("DATABASE_URL")
    if not url:
        raise ValueError(
            f"[{task_id}] No database_url provided and DATABASE_URL env var is not set"
        )

    logger.info("[%s] Executing query (dry_run=%s): %.120s", task_id, dry_run, query)

    try:
        import psycopg2
        import psycopg2.extras
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            f"[{task_id}] psycopg2 is not installed in the Airflow environment. "
            "Add it to requirements.txt."
        ) from exc

    with psycopg2.connect(url) as conn:
        conn.autocommit = False
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if dry_run:
                cur.execute(f"EXPLAIN {query}")
                plan = cur.fetchall()
                print(f"[DRY-RUN] [{task_id}] Query plan:")
                for row in plan:
                    print(" ", row["QUERY PLAN"])
                return None

            cur.execute(query)
            if fetch_results and cur.description:
                rows = cur.fetchmany(row_limit)
                result = [dict(r) for r in rows]
                logger.info("[%s] Query returned %d row(s)", task_id, len(result))
                for r in result:
                    print(f"  {r}")
                conn.commit()
                return result

            conn.commit()
            rowcount = cur.rowcount
            msg = f"[OK] [{task_id}] Query affected {rowcount} row(s)"
            logger.info(msg)
            print(msg)
            return None
