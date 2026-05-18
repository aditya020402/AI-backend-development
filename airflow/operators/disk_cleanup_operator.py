"""OrgDiskCleanupOperator — removes stale files to reclaim disk space.

Parameters
----------
task_id : str
target_directory : str    Absolute path to scan.
file_pattern : str        Glob pattern, e.g. "*.log" or "*.log.gz".  Default "*.log".
min_age_days : int        Only delete files older than this many days.  Default 7.
min_free_pct : float      Abort if free space after deletion would be below this %.
                          0 = no guard.  Default 0.
dry_run : bool            List files that would be deleted without deleting.  Default False.
"""
from __future__ import annotations

import fnmatch
import logging
import os
import shutil
import time

logger = logging.getLogger("sre.operators.disk_cleanup")


def _free_pct(path: str) -> float:
    usage = shutil.disk_usage(path)
    return usage.free / usage.total * 100


def org_disk_cleanup_operator(
    task_id: str,
    target_directory: str,
    file_pattern: str = "*.log",
    min_age_days: int = 7,
    min_free_pct: float = 0.0,
    dry_run: bool = False,
    **_kwargs,
) -> None:
    if not os.path.isdir(target_directory):
        logger.warning("[%s] Directory %s does not exist — skipping", task_id, target_directory)
        print(f"[SKIP] [{task_id}] {target_directory} not found")
        return

    cutoff = time.time() - min_age_days * 86_400
    deleted_count = 0
    freed_bytes = 0

    before_pct = _free_pct(target_directory)
    logger.info(
        "[%s] Scanning %s for files matching '%s' older than %d days (free=%.1f%%)",
        task_id, target_directory, file_pattern, min_age_days, before_pct,
    )

    for root, _dirs, files in os.walk(target_directory):
        for fname in files:
            if not fnmatch.fnmatch(fname, file_pattern):
                continue
            fpath = os.path.join(root, fname)
            try:
                stat = os.stat(fpath)
            except FileNotFoundError:
                continue
            if stat.st_mtime > cutoff:
                continue

            size = stat.st_size
            if dry_run:
                print(f"[DRY-RUN] [{task_id}] Would delete {fpath} ({size:,} bytes)")
            else:
                os.remove(fpath)
                freed_bytes += size
                deleted_count += 1
                logger.debug("[%s] Deleted %s (%d bytes)", task_id, fpath, size)

    after_pct = _free_pct(target_directory)

    if not dry_run and min_free_pct and after_pct < min_free_pct:
        raise RuntimeError(
            f"[{task_id}] Post-cleanup free space {after_pct:.1f}% is below "
            f"safety threshold {min_free_pct:.1f}%"
        )

    summary = (
        f"[{'DRY-RUN' if dry_run else 'OK'}] [{task_id}] "
        f"{'Would delete' if dry_run else 'Deleted'} {deleted_count} file(s), "
        f"freed {freed_bytes / 1_048_576:.2f} MB  "
        f"(disk free: {before_pct:.1f}% → {after_pct:.1f}%)"
    )
    logger.info(summary)
    print(summary)
