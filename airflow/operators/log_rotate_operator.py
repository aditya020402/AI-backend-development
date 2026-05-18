"""OrgLogRotateOperator — rotates oversized log files in a target directory.

A file is rotated when its size exceeds `max_size_mb`.  Rotation renames it to
`<name>.1`, shifting older rotations up by one index.  Files beyond `keep_count`
are deleted.  This mirrors what logrotate would do without relying on the system
daemon.

Parameters
----------
task_id : str
log_directory : str    Directory to scan.
file_pattern : str     Glob pattern to match log files.  Default "*.log".
max_size_mb : float    Rotate files larger than this.  Default 100.
keep_count : int       Maximum rotated copies to keep per file.  Default 5.
dry_run : bool         List candidates without rotating.  Default False.
"""
from __future__ import annotations

import fnmatch
import logging
import os

logger = logging.getLogger("sre.operators.log_rotate")


def _rotate_file(path: str, keep_count: int, dry_run: bool) -> bool:
    """Rotate a single file.  Returns True if a rotation happened."""
    # Shift existing rotations up
    for i in range(keep_count - 1, 0, -1):
        src = f"{path}.{i}"
        dst = f"{path}.{i + 1}"
        if os.path.exists(src):
            if i + 1 > keep_count:
                if not dry_run:
                    os.remove(src)
                logger.debug("Removing expired rotation: %s", src)
            else:
                if not dry_run:
                    os.rename(src, dst)

    # Rotate active log → .1
    if not dry_run:
        os.rename(path, f"{path}.1")
        # Create empty file so the writing process can continue without restart
        open(path, "a").close()
    return True


def org_log_rotate_operator(
    task_id: str,
    log_directory: str,
    file_pattern: str = "*.log",
    max_size_mb: float = 100.0,
    keep_count: int = 5,
    dry_run: bool = False,
    **_kwargs,
) -> None:
    if not os.path.isdir(log_directory):
        logger.warning("[%s] Directory %s not found — skipping", task_id, log_directory)
        print(f"[SKIP] [{task_id}] {log_directory} not found")
        return

    threshold_bytes = max_size_mb * 1_048_576
    rotated = 0

    for fname in os.listdir(log_directory):
        if not fnmatch.fnmatch(fname, file_pattern):
            continue
        fpath = os.path.join(log_directory, fname)
        if not os.path.isfile(fpath):
            continue

        size_mb = os.path.getsize(fpath) / 1_048_576
        if os.path.getsize(fpath) < threshold_bytes:
            logger.debug("[%s] %s is %.1f MB — below threshold, skipping", task_id, fname, size_mb)
            continue

        action = "Would rotate" if dry_run else "Rotating"
        logger.info("[%s] %s %s (%.1f MB)", task_id, action, fpath, size_mb)
        print(f"[{'DRY-RUN' if dry_run else 'OK'}] [{task_id}] {action} {fpath} ({size_mb:.1f} MB)")

        if _rotate_file(fpath, keep_count, dry_run):
            rotated += 1

    summary = f"[{'DRY-RUN' if dry_run else 'OK'}] [{task_id}] Rotated {rotated} file(s) in {log_directory}"
    logger.info(summary)
    print(summary)
