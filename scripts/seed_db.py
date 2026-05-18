#!/usr/bin/env python3
"""
Seed the PostgreSQL database with operator definitions and incident patterns.

Usage (from project root, with venv active):
    python scripts/seed_db.py

Requires OPENAI_API_KEY and POSTGRES_URI in .env (or environment).
"""
from __future__ import annotations

import asyncio
import os
import sys
import textwrap
from pathlib import Path

# Allow importing from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv()

import asyncpg
from openai import AsyncOpenAI

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
POSTGRES_URI = os.getenv("POSTGRES_URI", "postgresql://sre:sre@localhost:5432/sre_agent")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

client = AsyncOpenAI(api_key=OPENAI_API_KEY)


# ── Operator definitions ──────────────────────────────────────────────────────

OPERATORS: list[dict] = [
    {
        "operator_name": "OrgPrintOperator",
        "operator_class": "airflow.operators.print_operator.org_print_operator",
        "capabilities": ["logging", "message_output", "audit_trail", "notification"],
        "parameters_schema": {
            "message": {"type": "str", "required": True, "description": "Text to log"},
            "level": {"type": "str", "required": False, "default": "INFO", "enum": ["DEBUG","INFO","WARNING","ERROR"]},
            "context": {"type": "dict", "required": False, "description": "Extra key-value metadata"},
        },
        "is_destructive": False,
        "description": (
            "Emits a structured log message at a specified severity level. "
            "Use for audit trails, phase announcements, and human-readable status updates "
            "throughout a remediation workflow."
        ),
    },
    {
        "operator_name": "OrgServiceRestartOperator",
        "operator_class": "airflow.operators.service_operators.org_service_restart_operator",
        "capabilities": ["service_restart", "process_management", "systemd", "recovery"],
        "parameters_schema": {
            "service_name": {"type": "str", "required": True, "description": "systemd service name, e.g. 'nginx'"},
            "host": {"type": "str", "required": False, "description": "SSH hostname; omit for localhost"},
            "timeout": {"type": "int", "required": False, "default": 30},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": False,
        "description": (
            "Restarts a systemd-managed service on the local or a remote host via SSH. "
            "Used after config changes, memory leaks, or crash-loop recovery. "
            "Supports dry_run mode for safe pre-execution validation."
        ),
    },
    {
        "operator_name": "OrgServiceStatusOperator",
        "operator_class": "airflow.operators.service_operators.org_service_status_operator",
        "capabilities": ["service_status", "health_check", "monitoring", "verification"],
        "parameters_schema": {
            "service_name": {"type": "str", "required": True, "description": "systemd service name"},
            "host": {"type": "str", "required": False, "description": "SSH hostname; omit for localhost"},
            "expected_state": {"type": "str", "required": False, "default": "active", "enum": ["active","inactive","failed"]},
            "timeout": {"type": "int", "required": False, "default": 10},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": False,
        "description": (
            "Asserts that a systemd service is in the expected state (active/inactive/failed). "
            "Raises an exception if the actual state does not match, failing the DAG step. "
            "Use as a pre-check or post-restart verification gate."
        ),
    },
    {
        "operator_name": "OrgDiskCleanupOperator",
        "operator_class": "airflow.operators.disk_cleanup_operator.org_disk_cleanup_operator",
        "capabilities": ["disk_cleanup", "file_deletion", "storage_management", "log_cleanup"],
        "parameters_schema": {
            "target_directory": {"type": "str", "required": True, "description": "Absolute path to scan, e.g. '/var/log/nginx'"},
            "file_pattern": {"type": "str", "required": False, "default": "*.log", "description": "Glob pattern"},
            "min_age_days": {"type": "int", "required": False, "default": 7, "description": "Minimum file age in days"},
            "min_free_pct": {"type": "float", "required": False, "default": 0.0, "description": "Abort if free space falls below this %"},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": True,
        "description": (
            "Permanently deletes files matching a glob pattern that are older than N days "
            "in the target directory tree. Designed for log file cleanup to reclaim disk space. "
            "DESTRUCTIVE — use dry_run=True first. Supports a safety guard via min_free_pct."
        ),
    },
    {
        "operator_name": "OrgDbQueryOperator",
        "operator_class": "airflow.operators.db_query_operator.org_db_query_operator",
        "capabilities": ["database_query", "session_management", "connection_kill", "db_inspection"],
        "parameters_schema": {
            "query": {"type": "str", "required": True, "description": "SQL statement to execute"},
            "database_url": {"type": "str", "required": False, "description": "libpq URI; falls back to DATABASE_URL env var"},
            "fetch_results": {"type": "bool", "required": False, "default": True},
            "row_limit": {"type": "int", "required": False, "default": 100},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": False,
        "description": (
            "Executes a SQL statement against a PostgreSQL database. "
            "Use for reading pg_stat_activity, terminating idle sessions, "
            "running VACUUM, or any ad-hoc database inspection during remediation. "
            "Queries that terminate sessions or modify data should use dry_run=True for preview."
        ),
    },
    {
        "operator_name": "OrgHttpHealthCheckOperator",
        "operator_class": "airflow.operators.http_health_check_operator.org_http_health_check_operator",
        "capabilities": ["http_health_check", "endpoint_verification", "service_probe", "availability_check"],
        "parameters_schema": {
            "url": {"type": "str", "required": True, "description": "Full URL to probe, e.g. 'http://api.internal/health'"},
            "expected_status": {"type": "int", "required": False, "default": 200},
            "timeout": {"type": "int", "required": False, "default": 15},
            "retries": {"type": "int", "required": False, "default": 3},
            "retry_delay": {"type": "int", "required": False, "default": 5},
            "headers": {"type": "dict", "required": False, "description": "Optional HTTP headers"},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": False,
        "description": (
            "Probes an HTTP endpoint and asserts the response status matches the expected code. "
            "Retries with configurable delay before failing. "
            "Use after service restarts or deployments to confirm the service is accepting traffic."
        ),
    },
    {
        "operator_name": "OrgLogRotateOperator",
        "operator_class": "airflow.operators.log_rotate_operator.org_log_rotate_operator",
        "capabilities": ["log_rotation", "file_management", "disk_management"],
        "parameters_schema": {
            "log_directory": {"type": "str", "required": True, "description": "Directory containing log files"},
            "file_pattern": {"type": "str", "required": False, "default": "*.log"},
            "max_size_mb": {"type": "float", "required": False, "default": 100.0, "description": "Rotate files larger than this MB"},
            "keep_count": {"type": "int", "required": False, "default": 5, "description": "Number of rotated copies to keep"},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": False,
        "description": (
            "Rotates oversized log files in-place: renames the active log to .1, "
            "shifts previous rotations, and creates a fresh empty log file. "
            "Keeps up to keep_count copies and discards the rest."
        ),
    },
    {
        "operator_name": "OrgProcessKillOperator",
        "operator_class": "airflow.operators.process_kill_operator.org_process_kill_operator",
        "capabilities": ["process_kill", "process_management", "signal_send", "zombie_cleanup"],
        "parameters_schema": {
            "process_name": {"type": "str", "required": False, "description": "Substring matched against full command line via pgrep -f"},
            "pid": {"type": "int", "required": False, "description": "Explicit PID; takes priority over process_name"},
            "signal": {"type": "str", "required": False, "default": "SIGTERM", "enum": ["SIGTERM","SIGKILL","SIGHUP"]},
            "require_match": {"type": "bool", "required": False, "default": True},
            "dry_run": {"type": "bool", "required": False, "default": False},
        },
        "is_destructive": True,
        "description": (
            "Sends a POSIX signal (SIGTERM/SIGKILL/SIGHUP) to processes matching a name pattern "
            "or an explicit PID. DESTRUCTIVE when using SIGKILL. "
            "Use SIGTERM for graceful shutdown; escalate to SIGKILL only if the process is unresponsive."
        ),
    },
]


# ── Incident patterns ─────────────────────────────────────────────────────────

PATTERNS: list[dict] = [
    {
        "pattern_name": "disk_full_log_cleanup",
        "alert_type": "DiskFullAlert",
        "description": "Disk usage exceeds 90%: rotate active logs, delete old compressed logs, verify free space recovers.",
        "yaml_blueprint": textwrap.dedent("""\
            dag_id: disk_full_log_cleanup
            description: Remediate disk-full alert by rotating and purging old log files
            is_destructive: true
            steps:
              - task_id: announce_start
                operator: OrgPrintOperator
                parameters:
                  message: "Disk full remediation started"
                  level: INFO
                depends_on: []
              - task_id: rotate_active_logs
                operator: OrgLogRotateOperator
                parameters:
                  log_directory: /var/log
                  file_pattern: "*.log"
                  max_size_mb: 50
                  keep_count: 3
                depends_on: [announce_start]
              - task_id: delete_old_compressed_logs
                operator: OrgDiskCleanupOperator
                parameters:
                  target_directory: /var/log
                  file_pattern: "*.log.gz"
                  min_age_days: 7
                  dry_run: false
                depends_on: [rotate_active_logs]
              - task_id: verify_disk_free
                operator: OrgPrintOperator
                parameters:
                  message: "Disk cleanup complete — verify usage with monitoring dashboard"
                  level: INFO
                depends_on: [delete_old_compressed_logs]
        """),
    },
    {
        "pattern_name": "service_crash_loop_recovery",
        "alert_type": "ServiceDownAlert",
        "description": "A critical service has crashed or is in a crash-loop: pre-check, restart, then HTTP health verify.",
        "yaml_blueprint": textwrap.dedent("""\
            dag_id: service_crash_loop_recovery
            description: Check, restart, and verify a downed service
            is_destructive: false
            steps:
              - task_id: log_incident
                operator: OrgPrintOperator
                parameters:
                  message: "Service down alert received — beginning recovery"
                  level: WARNING
                depends_on: []
              - task_id: check_pre_status
                operator: OrgServiceStatusOperator
                parameters:
                  service_name: nginx
                  expected_state: failed
                depends_on: [log_incident]
              - task_id: restart_service
                operator: OrgServiceRestartOperator
                parameters:
                  service_name: nginx
                  timeout: 30
                depends_on: [check_pre_status]
              - task_id: http_health_check
                operator: OrgHttpHealthCheckOperator
                parameters:
                  url: http://localhost:80/health
                  expected_status: 200
                  retries: 5
                  retry_delay: 6
                depends_on: [restart_service]
              - task_id: confirm_active
                operator: OrgServiceStatusOperator
                parameters:
                  service_name: nginx
                  expected_state: active
                depends_on: [http_health_check]
        """),
    },
    {
        "pattern_name": "db_connection_pool_exhaustion",
        "alert_type": "DBConnectionPoolExhausted",
        "description": "PostgreSQL connection pool is exhausted: identify idle sessions, terminate them, verify connection count drops.",
        "yaml_blueprint": textwrap.dedent("""\
            dag_id: db_connection_pool_exhaustion
            description: Terminate idle PostgreSQL sessions to free up connection pool
            is_destructive: false
            steps:
              - task_id: log_alert
                operator: OrgPrintOperator
                parameters:
                  message: "DB connection pool exhaustion alert — inspecting idle sessions"
                  level: WARNING
                depends_on: []
              - task_id: query_idle_sessions
                operator: OrgDbQueryOperator
                parameters:
                  query: >
                    SELECT pid, usename, application_name, state, query_start
                    FROM pg_stat_activity
                    WHERE state = 'idle'
                      AND query_start < NOW() - INTERVAL '10 minutes'
                    ORDER BY query_start
                  fetch_results: true
                depends_on: [log_alert]
              - task_id: terminate_idle_sessions
                operator: OrgDbQueryOperator
                parameters:
                  query: >
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE state = 'idle'
                      AND query_start < NOW() - INTERVAL '10 minutes'
                  fetch_results: true
                depends_on: [query_idle_sessions]
              - task_id: verify_connection_count
                operator: OrgDbQueryOperator
                parameters:
                  query: "SELECT count(*) AS active_connections FROM pg_stat_activity WHERE state != 'idle'"
                  fetch_results: true
                depends_on: [terminate_idle_sessions]
        """),
    },
    {
        "pattern_name": "high_memory_process_kill",
        "alert_type": "HighMemoryAlert",
        "description": "Host memory usage exceeds 90%: identify the offending process, send SIGTERM, verify memory recovers.",
        "yaml_blueprint": textwrap.dedent("""\
            dag_id: high_memory_process_kill
            description: Kill memory-hogging process to recover host memory
            is_destructive: true
            steps:
              - task_id: announce
                operator: OrgPrintOperator
                parameters:
                  message: "High memory alert — identifying offending process"
                  level: WARNING
                depends_on: []
              - task_id: graceful_kill
                operator: OrgProcessKillOperator
                parameters:
                  process_name: java
                  signal: SIGTERM
                  require_match: false
                  dry_run: false
                depends_on: [announce]
              - task_id: confirm_kill
                operator: OrgPrintOperator
                parameters:
                  message: "SIGTERM sent — monitoring for memory recovery"
                  level: INFO
                depends_on: [graceful_kill]
        """),
    },
    {
        "pattern_name": "nginx_log_rotate_and_reload",
        "alert_type": "LargeLogFileAlert",
        "description": "Nginx access/error logs are too large: rotate them and send SIGHUP to reload nginx without downtime.",
        "yaml_blueprint": textwrap.dedent("""\
            dag_id: nginx_log_rotate_and_reload
            description: Rotate oversized nginx logs and reload nginx gracefully
            is_destructive: false
            steps:
              - task_id: rotate_nginx_logs
                operator: OrgLogRotateOperator
                parameters:
                  log_directory: /var/log/nginx
                  file_pattern: "*.log"
                  max_size_mb: 200
                  keep_count: 5
                depends_on: []
              - task_id: reload_nginx
                operator: OrgProcessKillOperator
                parameters:
                  process_name: nginx
                  signal: SIGHUP
                  require_match: true
                  dry_run: false
                depends_on: [rotate_nginx_logs]
              - task_id: verify_nginx_health
                operator: OrgHttpHealthCheckOperator
                parameters:
                  url: http://localhost:80/health
                  expected_status: 200
                  retries: 3
                  retry_delay: 3
                depends_on: [reload_nginx]
        """),
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

async def embed(text: str) -> list[float]:
    resp = await client.embeddings.create(input=text, model=EMBEDDING_MODEL)
    return resp.data[0].embedding


def vec_str(v: list[float]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


# ── Seed functions ────────────────────────────────────────────────────────────

async def seed_operators(conn: asyncpg.Connection) -> None:
    print(f"\n📦 Seeding {len(OPERATORS)} operator(s)…")
    for op in OPERATORS:
        embed_text = op["description"] + " " + " ".join(op["capabilities"])
        vec = await embed(embed_text)

        import json
        await conn.execute(
            """
            INSERT INTO operator_registry
                (operator_name, operator_class, capabilities, parameters_schema,
                 is_destructive, description, embedding)
            VALUES ($1, $2, $3::jsonb, $4::jsonb, $5, $6, $7::vector)
            ON CONFLICT (operator_name) DO UPDATE SET
                operator_class    = EXCLUDED.operator_class,
                capabilities      = EXCLUDED.capabilities,
                parameters_schema = EXCLUDED.parameters_schema,
                is_destructive    = EXCLUDED.is_destructive,
                description       = EXCLUDED.description,
                embedding         = EXCLUDED.embedding
            """,
            op["operator_name"],
            op["operator_class"],
            json.dumps(op["capabilities"]),
            json.dumps(op["parameters_schema"]),
            op["is_destructive"],
            op["description"],
            vec_str(vec),
        )
        print(f"  ✓ {op['operator_name']}  (destructive={op['is_destructive']})")


async def seed_patterns(conn: asyncpg.Connection) -> None:
    print(f"\n📋 Seeding {len(PATTERNS)} incident pattern(s)…")
    for pat in PATTERNS:
        embed_text = pat["description"] + " " + pat["alert_type"] + " " + pat["yaml_blueprint"]
        vec = await embed(embed_text)

        await conn.execute(
            """
            INSERT INTO incident_patterns
                (pattern_name, alert_type, yaml_blueprint, description, embedding)
            VALUES ($1, $2, $3, $4, $5::vector)
            ON CONFLICT DO NOTHING
            """,
            pat["pattern_name"],
            pat["alert_type"],
            pat["yaml_blueprint"],
            pat["description"],
            vec_str(vec),
        )
        print(f"  ✓ {pat['pattern_name']}  ({pat['alert_type']})")


async def main() -> None:
    # asyncpg uses postgresql:// URI directly
    dsn = POSTGRES_URI.replace("postgresql+asyncpg://", "postgresql://")
    print(f"Connecting to {dsn.split('@')[-1]} …")

    conn = await asyncpg.connect(dsn)
    try:
        await seed_operators(conn)
        await seed_patterns(conn)
        print("\n✅ Seed complete.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
