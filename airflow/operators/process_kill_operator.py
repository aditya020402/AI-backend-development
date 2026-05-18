"""OrgProcessKillOperator — sends a signal to one or more OS processes.

Specify either `process_name` (matched against the full command line via pgrep)
or an explicit `pid`.  Defaults to SIGTERM; use SIGKILL only when the process
is unresponsive.

Parameters
----------
task_id : str
process_name : str, optional   Name or command-line substring to match (pgrep -f).
pid : int, optional             Explicit PID.  Takes priority over process_name.
signal : str                    Signal name: SIGTERM | SIGKILL | SIGHUP.  Default SIGTERM.
require_match : bool            Raise if no matching process found.  Default True.
dry_run : bool                  List matches without sending signal.  Default False.
"""
from __future__ import annotations

import logging
import os
import signal as signal_module
import subprocess

logger = logging.getLogger("sre.operators.process_kill")

_SIGNAL_MAP = {
    "SIGTERM": signal_module.SIGTERM,
    "SIGKILL": signal_module.SIGKILL,
    "SIGHUP":  signal_module.SIGHUP,
}


def _pids_by_name(process_name: str) -> list[int]:
    result = subprocess.run(
        ["pgrep", "-f", process_name],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        return []
    return [int(p) for p in result.stdout.strip().splitlines() if p.strip().isdigit()]


def org_process_kill_operator(
    task_id: str,
    process_name: str | None = None,
    pid: int | None = None,
    signal: str = "SIGTERM",
    require_match: bool = True,
    dry_run: bool = False,
    **_kwargs,
) -> None:
    sig = _SIGNAL_MAP.get(signal.upper())
    if sig is None:
        raise ValueError(f"[{task_id}] Unknown signal '{signal}'. Use SIGTERM, SIGKILL, or SIGHUP.")

    if pid is not None:
        pids = [pid]
        label = f"PID {pid}"
    elif process_name:
        pids = _pids_by_name(process_name)
        label = f"'{process_name}'"
    else:
        raise ValueError(f"[{task_id}] Specify either process_name or pid.")

    if not pids:
        msg = f"[{task_id}] No processes found matching {label}"
        if require_match:
            raise RuntimeError(msg)
        logger.warning(msg)
        print(f"[SKIP] {msg}")
        return

    logger.info("[%s] Sending %s to %d process(es) matching %s: %s", task_id, signal, len(pids), label, pids)

    for p in pids:
        action = "Would send" if dry_run else "Sending"
        print(f"[{'DRY-RUN' if dry_run else 'OK'}] [{task_id}] {action} {signal} → PID {p}")
        if not dry_run:
            try:
                os.kill(p, sig)
                logger.info("[%s] Sent %s to PID %d", task_id, signal, p)
            except ProcessLookupError:
                logger.warning("[%s] PID %d already gone", task_id, p)
            except PermissionError as exc:
                raise RuntimeError(
                    f"[{task_id}] Permission denied sending {signal} to PID {p}. "
                    "Ensure the Airflow worker runs with sufficient privileges."
                ) from exc
