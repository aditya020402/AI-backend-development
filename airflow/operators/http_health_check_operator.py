"""OrgHttpHealthCheckOperator — verifies that an HTTP endpoint is reachable and healthy.

Parameters
----------
task_id : str
url : str               The endpoint to probe.
expected_status : int   HTTP status that counts as healthy.  Default 200.
timeout : int           Request timeout in seconds.  Default 15.
retries : int           Number of attempts before failing.  Default 3.
retry_delay : int       Seconds between attempts.  Default 5.
dry_run : bool          Print intent only.  Default False.
headers : dict          Optional request headers (e.g. Authorization).
"""
from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request

logger = logging.getLogger("sre.operators.http_health_check")


def org_http_health_check_operator(
    task_id: str,
    url: str,
    expected_status: int = 200,
    timeout: int = 15,
    retries: int = 3,
    retry_delay: int = 5,
    dry_run: bool = False,
    headers: dict | None = None,
    **_kwargs,
) -> None:
    logger.info("[%s] Health-checking %s (expect HTTP %d)", task_id, url, expected_status)

    if dry_run:
        print(f"[DRY-RUN] [{task_id}] Would GET {url} and assert status={expected_status}")
        return

    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        except Exception as exc:
            last_exc = exc
            logger.warning("[%s] Attempt %d/%d failed: %s", task_id, attempt, retries, exc)
            if attempt < retries:
                time.sleep(retry_delay)
            continue

        if status == expected_status:
            msg = f"[OK] [{task_id}] {url} → HTTP {status} ✓ (attempt {attempt}/{retries})"
            logger.info(msg)
            print(msg)
            return

        logger.warning(
            "[%s] Attempt %d/%d: expected %d, got %d",
            task_id, attempt, retries, expected_status, status,
        )
        last_exc = ValueError(f"HTTP {status}")
        if attempt < retries:
            time.sleep(retry_delay)

    raise RuntimeError(
        f"[{task_id}] Health check for {url} failed after {retries} attempt(s). "
        f"Last error: {last_exc}"
    )
