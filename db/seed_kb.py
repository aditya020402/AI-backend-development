"""
Seed the troubleshooting_knowledge_base with comprehensive SRE runbook articles.
Run inside the api container:
  docker exec -it ai-code-gen-api-1 python /app/db/seed_kb.py
"""
import asyncio
import os
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import text

_raw_db_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URI", "")
DATABASE_URL = _raw_db_url.replace("postgresql://", "postgresql+asyncpg://")
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

ARTICLES = [
    # ── 1 ───────────────────────────────────────────────────────────────────
    {
        "title": "Service Restart Loop / CrashLoopBackOff Runbook",
        "alert_type": "service_crash_loop",
        "content": """## Service Restart Loop / CrashLoopBackOff

**Symptoms**: Service restarts repeatedly (>3 times in 5 minutes), exit code non-zero, systemd shows "start-limit-hit" or Kubernetes shows CrashLoopBackOff status.

**Common Root Causes**
- Configuration file syntax error or missing environment variable
- Dependency service unavailable at startup (DB, cache, upstream API)
- Port already bound by a previous zombie process
- Insufficient memory — OOM kill on startup
- Corrupted data directory or missing required file
- Permission denied on socket, log file, or data directory

**Diagnosis Steps**
1. Check exit code: `systemctl status <service>` or `kubectl describe pod <pod>`
2. Read last 200 lines of logs: `journalctl -u <service> -n 200 --no-pager` or `kubectl logs <pod> --previous`
3. Verify configuration: `<service> --check-config` or equivalent dry-run flag
4. Check dependency availability: `curl -f http://dependency:port/health`
5. Look for OOM events: `dmesg | grep -i "out of memory"` or `kubectl get events | grep OOM`
6. Check port conflicts: `ss -tlnp | grep <port>`
7. Verify file permissions: `ls -la /var/run/<service>/ /var/log/<service>/`

**Remediation Actions**
1. If config error: correct configuration file, reload — `systemctl daemon-reload && systemctl restart <service>`
2. If dependency unavailable: wait for dependency or restart dependency first, then restart service
3. If port conflict: kill stale process `pkill -f <old-process>`, then restart
4. If OOM: increase memory limit or reduce service heap/worker count in config
5. If permission issue: `chown -R <service-user>:<service-group> /var/log/<service>` then restart
6. Emergency: reset systemd failure counter `systemctl reset-failed <service>` then start

**Prevention**
- Implement readiness probes before marking service healthy
- Add startup dependency checks in service unit file (`After=` and `Requires=` directives)
- Set `RestartSec=10` and `StartLimitIntervalSec=60` to slow crash loops
- Alert on exit codes — exit 0 vs exit 1 vs OOM kill (exit 137) have different root causes""",
    },

    # ── 2 ───────────────────────────────────────────────────────────────────
    {
        "title": "Out of Memory (OOM) Kill Runbook",
        "alert_type": "oom_kill",
        "content": """## Out of Memory (OOM) Kill

**Symptoms**: Process killed unexpectedly, `dmesg` shows "Out of memory: Kill process", exit code 137, container restart with OOMKilled reason.

**Common Root Causes**
- Memory leak in application (heap grows unbounded)
- Traffic spike causing more concurrent requests than memory budget allows
- Large in-memory data processing (bulk imports, analytics queries)
- JVM/Node.js heap too small for actual workload
- Memory limit set too low relative to actual needs
- Swap disabled — kernel kills processes immediately when RAM exhausted

**Diagnosis Steps**
1. Confirm OOM kill: `dmesg -T | grep -i "oom|killed process" | tail -20`
2. Identify the killed process and its memory at kill time in dmesg output
3. Check current memory usage: `free -h` and `cat /proc/meminfo`
4. Find top memory consumers: `ps aux --sort=-%mem | head -15`
5. Check for memory leak trend: `while true; do ps -o pid,rss,cmd -p <pid>; sleep 5; done`
6. Review application heap metrics if available (JMX, Node.js `--expose-gc`)
7. Check if swap is enabled: `swapon --show`

**Remediation Actions**
1. Immediate: restart the killed service to restore availability
2. If memory leak confirmed: roll back to previous version or apply hot patch
3. Increase memory limit (container) or add swap space as temporary relief
4. For JVM: tune `-Xmx` (max heap) and `-Xms` (initial heap), enable GC logging
5. For Node.js: set `--max-old-space-size` and monitor heap with `process.memoryUsage()`
6. Horizontal scale: add more instances behind load balancer to distribute memory load
7. Enable memory profiling in next deployment to capture allocation sites

**Prevention**
- Set memory requests AND limits in Kubernetes (different values create headroom)
- Configure `-XX:+HeapDumpOnOutOfMemoryError` for JVM services
- Alert at 80% memory usage — before OOM kill happens
- Run regular memory profiling in staging with production-like traffic""",
    },

    # ── 3 ───────────────────────────────────────────────────────────────────
    {
        "title": "JVM Heap Exhaustion and Garbage Collection Runbook",
        "alert_type": "jvm_heap",
        "content": """## JVM Heap Exhaustion and Garbage Collection Issues

**Symptoms**: `java.lang.OutOfMemoryError: Java heap space`, Full GC pauses >2 seconds, GC overhead >30% CPU, application latency spikes correlating with GC events, process killed with exit 137.

**Common Root Causes**
- Heap size (`-Xmx`) too small for workload
- Memory leak: objects referenced longer than their useful life (listeners, caches, thread-locals)
- Large object allocation without pooling (parsing large XML/JSON payloads)
- G1GC region sizing mismatch for large allocations
- Old generation filling up faster than GC can reclaim

**Diagnosis Steps**
1. Check GC logs: `grep "GC pause|Full GC" /var/log/<service>/gc.log | tail -30`
2. Current heap usage via JMX: `jstat -gcutil <pid> 1000 10`
3. Thread dump for leak suspects: `jcmd <pid> Thread.print` or `kill -3 <pid>`
4. Heap dump (if service still running): `jmap -dump:format=b,file=/tmp/heap.hprof <pid>`
5. Analyse dump with Eclipse MAT or `jhat /tmp/heap.hprof` to find retention paths
6. Check `-Xmx` setting: `ps aux | grep java | grep Xmx`

**Remediation Actions**
1. Immediate relief: restart JVM to recover heap (temporary — root cause persists)
2. Increase `-Xmx` if current setting is clearly too low for workload: edit startup script, restart
3. Switch GC algorithm: `-XX:+UseG1GC` (balanced) or `-XX:+UseZGC` (low-latency, JDK 15+)
4. Force GC for diagnostic purposes: `jcmd <pid> GC.run` (do not use in production regularly)
5. Tune G1GC: `-XX:G1HeapRegionSize=16m -XX:MaxGCPauseMillis=200`
6. If memory leak confirmed: deploy patched version, redirect traffic first
7. Enable heap dump on OOM: `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/tmp/`

**GC Tuning Quick Reference**
- `-Xms` = initial heap (set equal to `-Xmx` to avoid resizing pauses)
- `-Xmx` = max heap (start at 75% of available RAM, leaving room for off-heap)
- `-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/var/log/gc.log` for logging
- `-XX:+UseGCLogFileRotation -XX:NumberOfGCLogFiles=5 -XX:GCLogFileSize=20M`

**Prevention**
- Alert when old generation >70% after Full GC
- Weekly heap dump analysis in staging
- Implement `WeakReference` or `SoftReference` for caches""",
    },

    # ── 4 ───────────────────────────────────────────────────────────────────
    {
        "title": "High Memory Usage (Non-JVM) Runbook",
        "alert_type": "high_memory",
        "content": """## High Memory Usage — Non-JVM Services

**Symptoms**: RSS memory >85% of limit, page cache swapping, slow response times, host-level memory alerts, `dmesg` starting to show memory pressure warnings.

**Common Root Causes**
- Python/Node.js memory leak (unreleased references, circular closures, event listener accumulation)
- Large in-memory caches without eviction policy
- Worker count too high for available memory (e.g. Gunicorn/uWSGI workers × per-worker usage)
- Celery/worker tasks accumulating results in memory
- C extension memory leak (libxml2, PIL/Pillow, numpy large arrays)
- Connection pool holding idle connections that consume memory

**Diagnosis Steps**
1. Identify top processes: `ps aux --sort=-%mem | head -20`
2. Per-process memory map: `pmap -x <pid> | sort -k3 -nr | head -20`
3. Python heap: `pip install memray && memray run --output /tmp/mem.bin app.py`
4. Node.js heap snapshot: send SIGUSR2 if `--heapsnapshot-signal=SIGUSR2` configured
5. Check worker count vs available RAM: `nproc` vs workers × per-worker-mb
6. Trend analysis: `vmstat 5 12` to see if memory grows or is stable

**Remediation Actions**
1. Immediate: restart the process to reclaim leaked memory (temporary)
2. Reduce Gunicorn workers: `--workers $((2 * $(nproc) + 1))` — halve if memory-constrained
3. Enable worker recycling: Gunicorn `--max-requests 1000 --max-requests-jitter 50`
4. Clear application-level caches via API endpoint or cache flush command
5. Tune connection pool size: set `pool_size` and `max_overflow` in SQLAlchemy
6. Enable Python tracemalloc in next deployment: `PYTHONTRACEMALLOC=1`

**Prevention**
- Set per-worker memory budget and alert when exceeded
- Implement cache TTL and max-size on all in-memory caches
- Worker restart on memory threshold (`--max-requests` in Gunicorn)""",
    },

    # ── 5 ───────────────────────────────────────────────────────────────────
    {
        "title": "CPU Spike and Throttling Runbook",
        "alert_type": "high_cpu",
        "content": """## CPU Spike and Throttling

**Symptoms**: CPU usage >90% sustained, container CPU throttled (Kubernetes `container_cpu_cfs_throttled_seconds` rising), application latency increases 3–10×, load average exceeds CPU count.

**Common Root Causes**
- Unoptimized query or algorithm causing hot loop
- Spike in traffic — more requests than CPU budget
- Background job (GC, reindex, backup, cron) competing with foreground traffic
- Runaway process (infinite loop due to bug, corrupted input)
- CPU limit set too low (container throttling even when host CPU is available)
- Cryptographic work without hardware acceleration (TLS handshakes at scale)

**Diagnosis Steps**
1. Identify hot processes: `top -b -n1 | head -20` or `htop` (sort by CPU)
2. Per-thread CPU: `ps -eLf | awk '{print $2, $3, $5}' | sort -k3 -rn | head -20`
3. System-wide CPU breakdown: `vmstat 1 10` (us=user, sy=system, wa=iowait)
4. Profile running process: `perf top -p <pid>` or `py-spy top --pid <pid>` for Python
5. Check I/O wait — high wa% means disk is the actual bottleneck, not CPU
6. Kubernetes: check `kubectl top pod` and `kubectl describe pod` for throttling events
7. Identify which endpoint/function: check application APM or access logs for slow paths

**Remediation Actions**
1. If runaway process: `kill -9 <pid>` then investigate before restarting
2. If traffic spike: scale out horizontally, enable rate limiting or circuit breaker
3. If background job: reschedule to off-peak hours, add `nice -n 10` or `ionice`
4. Offload cron job: `systemctl stop <cron-job>.service` until load normalises
5. Kubernetes: increase CPU limit/request temporarily: `kubectl set resources deployment <name> --limits=cpu=2`
6. If specific function: add caching, optimise query, or add async processing

**Prevention**
- CPU budget: set requests (guaranteed) and limits (max) differently in Kubernetes
- Profile before releasing CPU-intensive features
- Alert at 80% CPU sustained for >2 minutes — before throttling begins
- Async/queue long-running tasks rather than blocking request handlers""",
    },

    # ── 6 ───────────────────────────────────────────────────────────────────
    {
        "title": "Nginx / Load Balancer 502 Bad Gateway Runbook",
        "alert_type": "502_bad_gateway",
        "content": """## Nginx / Load Balancer 502 Bad Gateway

**Symptoms**: HTTP 502 responses from load balancer or reverse proxy, upstream connect() failed or upstream sent invalid header errors in nginx error log, application health checks failing.

**Common Root Causes**
- All upstream application instances are down or overloaded
- Application started but not yet ready (slow startup, DB migrations running)
- Upstream connection timeout — application takes too long to respond
- Unix socket or TCP port mismatch between nginx config and application
- keepalive timeout mismatch between nginx and upstream
- Application silently crashed — process exists but not accepting connections

**Diagnosis Steps**
1. Check nginx error log: `tail -100 /var/log/nginx/error.log | grep "upstream"`
2. Test upstream directly: `curl -v http://127.0.0.1:<app-port>/health`
3. Check if application process is running: `systemctl status <app>` or `pgrep -a gunicorn`
4. Check upstream socket/port in nginx config: `grep upstream /etc/nginx/sites-enabled/*`
5. Check if application port is listening: `ss -tlnp | grep <port>`
6. Review application logs for errors: `journalctl -u <app> -n 100 --no-pager`
7. Check upstream response time: `curl -w "%{time_total}" http://upstream/health`

**Remediation Actions**
1. If upstream down: restart application service `systemctl restart <app>`
2. If all instances down: scale up, check for cascading failure from dependency
3. If slow startup: increase `proxy_connect_timeout` and `proxy_read_timeout` in nginx temporarily
4. If socket mismatch: fix nginx upstream address, `nginx -t` to validate, `nginx -s reload`
5. If overloaded: reduce max workers, enable nginx buffering, add upstream instances
6. Reload nginx after config fix: `nginx -s reload` (zero-downtime)

**Nginx Config Quick Reference**
- `proxy_connect_timeout 10s` — time to establish connection to upstream
- `proxy_read_timeout 60s` — time to wait for upstream response
- `upstream { keepalive 32; }` — reuse connections
- `proxy_next_upstream error timeout http_502` — retry on another upstream""",
    },

    # ── 7 ───────────────────────────────────────────────────────────────────
    {
        "title": "Database Slow Queries and Lock Contention Runbook",
        "alert_type": "db_slow_query",
        "content": """## Database Slow Queries and Lock Contention

**Symptoms**: Query latency p99 >1s (was <100ms), `pg_stat_activity` shows many `waiting` states, application timeouts with "could not obtain lock" or "statement timeout", connection pool exhaustion.

**Common Root Causes**
- Missing index on a frequently queried column after table growth
- Long-running transaction holding locks and blocking others
- N+1 query pattern — 100s of small queries instead of one JOIN
- Autovacuum falling behind on high-write tables (table bloat → slow seq scans)
- Inefficient query plan after statistics becoming stale (`ANALYZE` needed)
- DDL migration running on large table holding AccessExclusiveLock

**Diagnosis Steps**
1. Find slow queries: `SELECT query, calls, mean_exec_time, total_exec_time FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 10;`
2. Find blocking queries: `SELECT pid, wait_event_type, wait_event, state, query FROM pg_stat_activity WHERE wait_event IS NOT NULL;`
3. Find lock conflicts: `SELECT blocking_pid, blocked_pid, blocked_query FROM pg_blocking_pids(blocked_pid) AS blocking_pid JOIN pg_stat_activity ON pid = blocked_pid;`
4. Check table bloat: `SELECT schemaname, tablename, n_dead_tup, n_live_tup FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;`
5. EXPLAIN the slow query: `EXPLAIN (ANALYZE, BUFFERS) <slow query>;`
6. Check missing indexes: look for Seq Scans on large tables in EXPLAIN output

**Remediation Actions**
1. Kill blocking query: `SELECT pg_cancel_backend(<blocking_pid>);` (soft) or `pg_terminate_backend`
2. Kill long idle transaction: `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND query_start < NOW() - INTERVAL '5 minutes';`
3. Create index CONCURRENTLY (no table lock): `CREATE INDEX CONCURRENTLY idx_name ON table(column);`
4. Force statistics refresh: `ANALYZE <tablename>;`
5. Manual vacuum: `VACUUM ANALYZE <tablename>;`
6. Set statement timeout to prevent runaway queries: `ALTER ROLE appuser SET statement_timeout = '30s';`

**Prevention**
- `pg_stat_statements` extension always enabled
- Alert on `mean_exec_time` >500ms for top queries
- `idle_in_transaction_session_timeout = '5min'` in postgresql.conf
- Index review after any table exceeds 10M rows""",
    },

    # ── 8 ───────────────────────────────────────────────────────────────────
    {
        "title": "Database Replication Lag Runbook",
        "alert_type": "db_replication_lag",
        "content": """## Database Replication Lag (PostgreSQL Streaming Replication)

**Symptoms**: Replica lag >30 seconds, read replicas serving stale data, `pg_stat_replication` shows large `write_lag` or `replay_lag`, replica promotion taking longer than RTO allows.

**Common Root Causes**
- High write throughput overwhelming replica apply rate
- Long-running query on replica blocking WAL replay (hot standby conflict)
- Network bandwidth saturation between primary and replica
- Replica disk I/O bottleneck — WAL apply slower than WAL receive
- Replication slot not being consumed — WAL accumulating on primary (disk risk)
- Primary vacuum generating large amounts of WAL

**Diagnosis Steps**
1. Check current lag on primary: `SELECT client_addr, write_lag, flush_lag, replay_lag FROM pg_stat_replication;`
2. On replica: `SELECT now() - pg_last_xact_replay_timestamp() AS replication_lag;`
3. Check for standby conflicts: `SELECT pid, query, wait_event FROM pg_stat_activity WHERE wait_event = 'RecoveryConflictSnapshot';`
4. Check WAL sender/receiver: `SELECT * FROM pg_stat_wal_receiver;` on replica
5. Check disk on replica: `iostat -x 1 5` — look for %util approaching 100%
6. Check replication slots not being consumed: `SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS lag FROM pg_replication_slots;`

**Remediation Actions**
1. If standby conflict: set `hot_standby_feedback = on` (prevents vacuum killing replica queries)
2. Increase `max_standby_streaming_delay` to allow replica to catch up: `ALTER SYSTEM SET max_standby_streaming_delay = '30s'; SELECT pg_reload_conf();`
3. Cancel conflicting replica queries: `SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE wait_event = 'RecoveryConflictSnapshot';`
4. If network: check bandwidth, consider `wal_compression = on` on primary
5. Drop unused replication slots to free WAL: `SELECT pg_drop_replication_slot('unused_slot');`
6. Temporarily redirect read traffic to primary if replica lag is unacceptable

**Prevention**
- Alert when lag >10 seconds
- Set `wal_keep_size` appropriate for lag tolerance
- Monitor `pg_replication_slots` — unattended slots can exhaust primary disk""",
    },

    # ── 9 ───────────────────────────────────────────────────────────────────
    {
        "title": "Kafka Consumer Lag / Message Queue Backlog Runbook",
        "alert_type": "kafka_consumer_lag",
        "content": """## Kafka Consumer Lag / Message Queue Backlog

**Symptoms**: Consumer group lag growing (messages produced faster than consumed), processing latency increasing, downstream services receiving stale data, consumer group in rebalancing state.

**Common Root Causes**
- Consumer processing logic too slow for producer throughput
- Consumer crashed or was removed from group — partitions reassigned slowly
- Network partition between consumer and broker
- Consumer paused waiting on slow downstream dependency (DB write bottleneck)
- Rebalance storm — consumers joining/leaving frequently (JVM GC pauses, OOM restarts)
- Message deserialization errors causing poison pill retries

**Diagnosis Steps**
1. Check consumer group lag: `kafka-consumer-groups.sh --bootstrap-server <broker>:9092 --describe --group <group-id>`
2. Check consumer group state: look for `State: Stable` vs `Rebalancing`
3. Find partition with most lag: identify which partition is furthest behind
4. Check consumer logs for errors: `journalctl -u kafka-consumer -n 200 | grep -E "ERROR|WARN|rebalance"`
5. Check broker health: `kafka-topics.sh --bootstrap-server <broker>:9092 --list`
6. Check consumer throughput metric (records/sec consumed vs produced)
7. Look for poison pills: repeated errors on same offset — `kafka-console-consumer.sh --offset <n> --partition <p>`

**Remediation Actions**
1. Scale consumers: increase consumer count up to partition count (max parallelism)
2. Restart crashed consumers: `systemctl restart kafka-consumer`
3. If poison pill: skip bad offset `kafka-consumer-groups.sh --reset-offsets --to-offset <n+1> --partition <p> --execute`
4. Increase consumer poll interval if processing is slow: `max.poll.records=50` (reduce batch size)
5. Increase `session.timeout.ms` if GC pauses cause spurious rebalances
6. If downstream DB is bottleneck: batch DB writes, add connection pool, or use async writes
7. Temporary: pause non-critical consumer groups to prioritize critical ones

**Prevention**
- Alert when lag >10,000 messages or lag growth rate >0
- Set `group.id` per consumer application, not per instance
- Use `auto.offset.reset=latest` only in development; use `earliest` in production""",
    },

    # ── 10 ──────────────────────────────────────────────────────────────────
    {
        "title": "File Descriptor Exhaustion Runbook",
        "alert_type": "fd_exhaustion",
        "content": """## File Descriptor Exhaustion

**Symptoms**: `Too many open files` errors in application logs, new connections refused, new files cannot be created, `accept: too many open files` in nginx/service logs.

**Common Root Causes**
- File descriptor leak — connections/files opened but never closed (missing `close()` calls)
- System limit (ulimit) too low for workload
- Each request creates a new DB connection without pooling
- Log files rotated but old file descriptors not released (service not reloaded after logrotate)
- Each microservice call opens a new TCP connection without keep-alive

**Diagnosis Steps**
1. Check current FD usage per process: `lsof -p <pid> | wc -l` and `ls /proc/<pid>/fd | wc -l`
2. Check system-wide: `cat /proc/sys/fs/file-nr` (open / free / max)
3. Check per-process limit: `cat /proc/<pid>/limits | grep "open files"`
4. Find FD leak suspects: `lsof -p <pid> | awk '{print $5}' | sort | uniq -c | sort -rn | head -10`
5. Find top FD consumers: `lsof 2>/dev/null | awk '{print $1}' | sort | uniq -c | sort -rn | head -10`
6. Check for socket leaks specifically: `ss -s` and `cat /proc/net/sockstat`

**Remediation Actions**
1. Immediate relief (does not fix leak): `ulimit -n 65536` then restart affected service
2. Permanent per-service limit: edit `/etc/security/limits.conf`:
   `<service-user> soft nofile 65536`
   `<service-user> hard nofile 65536`
3. For systemd services: add `LimitNOFILE=65536` to `[Service]` section, `systemctl daemon-reload`
4. Reload service after logrotate to release old file descriptors (triggers `copytruncate` or `create`)
5. Implement connection pooling if each request opens a new DB connection
6. If FD leak confirmed in code: hotfix and deploy; meanwhile restart periodically

**System-wide Limit Increase (emergency)**
```
sysctl -w fs.file-max=2097152
echo "fs.file-max=2097152" >> /etc/sysctl.conf
```

**Prevention**
- Alert when FD usage >80% of limit
- Use context managers / `with` statements in Python, try-with-resources in Java
- Connection pooling for all database and external service connections""",
    },

    # ── 11 ──────────────────────────────────────────────────────────────────
    {
        "title": "SSL/TLS Certificate Expiry Runbook",
        "alert_type": "ssl_cert_expiry",
        "content": """## SSL/TLS Certificate Expiry

**Symptoms**: HTTPS connections failing with `SSL_ERROR_RX_RECORD_TOO_LONG` or `certificate has expired`, browser showing security warning, monitoring alert for cert expiring in <30 days.

**Common Root Causes**
- Auto-renewal cron job (certbot/acme.sh) failed silently
- DNS validation failed during Let's Encrypt renewal (DNS propagation lag, wrong credentials)
- Rate limit hit on Let's Encrypt (>5 certs per domain per week)
- Manual certificate from CA expired and was not renewed in time
- Certificate renewed but nginx/service not reloaded to pick up new cert
- Wrong certificate path configured — service still reading old expired cert

**Diagnosis Steps**
1. Check cert expiry: `echo | openssl s_client -connect <host>:443 2>/dev/null | openssl x509 -noout -dates`
2. Check local cert file: `openssl x509 -in /etc/letsencrypt/live/<domain>/cert.pem -noout -dates`
3. Check certbot renewal log: `cat /var/log/letsencrypt/letsencrypt.log | tail -50`
4. Test renewal dry-run: `certbot renew --dry-run`
5. Check if service loaded new cert: compare cert fingerprint between file and live connection
   `openssl x509 -in /etc/letsencrypt/live/<domain>/cert.pem -noout -fingerprint`
   `echo | openssl s_client -connect <host>:443 2>/dev/null | openssl x509 -noout -fingerprint`
6. Check cron: `crontab -l | grep certbot` and `systemctl status certbot.timer`

**Remediation Actions**
1. Immediate renewal (HTTP-01 challenge): `certbot renew --force-renewal`
2. If HTTP challenge blocked: use DNS challenge `certbot certonly --dns-cloudflare -d <domain>`
3. Reload nginx after renewal: `nginx -t && systemctl reload nginx`
4. If rate limited: use staging environment or wait 7 days; use existing valid cert from backup
5. Emergency self-signed cert while resolving: `openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 7 -nodes`
6. Restart certbot timer: `systemctl enable --now certbot.timer`

**Prevention**
- Alert at 30 days, 14 days, 7 days, 1 day before expiry
- Use `certbot renew --post-hook "systemctl reload nginx"` to auto-reload
- Store renewal logs and alert on failure
- Prefer wildcard certificates with DNS challenge for multiple subdomains""",
    },

    # ── 12 ──────────────────────────────────────────────────────────────────
    {
        "title": "Network Latency and Packet Loss Runbook",
        "alert_type": "network_latency",
        "content": """## Network Latency and Packet Loss

**Symptoms**: Service-to-service call latency increased 5–50×, intermittent timeouts, TCP retransmits visible in metrics, `ping` showing >10% packet loss to target host, traceroute showing latency spike at specific hop.

**Common Root Causes**
- Network congestion on uplink or between data center racks
- NIC or switch hardware failure causing partial packet drops
- MTU mismatch causing fragmentation (common with VPN or overlay networks)
- ARP table overflow on switch — packets being flooded
- QoS policy misconfiguration throttling specific traffic type
- DNS resolution latency (requests waiting for DNS before even connecting)
- TCP buffer bloat — buffers too large causing bufferbloat under load

**Diagnosis Steps**
1. Basic connectivity: `ping -c 100 <target>` — check for loss and jitter
2. Traceroute to find problem hop: `mtr --report --report-cycles 30 <target>`
3. Check TCP retransmits: `ss -s | grep retrans` and `netstat -s | grep retransmit`
4. Check NIC errors: `ip -s link show <interface>` — look for RX/TX errors and drops
5. DNS latency: `dig <hostname> | grep "Query time"` — should be <50ms
6. MTU check: `ping -M do -s 1472 <gateway>` — if fails, MTU issue exists
7. Bandwidth test between hosts: `iperf3 -c <target>` to rule out bandwidth saturation

**Remediation Actions**
1. If DNS slow: switch to local resolver cache `127.0.0.1:53`, check `/etc/resolv.conf`
2. NIC errors: `ethtool -S <interface> | grep error` then replace cable or SFP if hardware issue
3. MTU mismatch: set lower MTU `ip link set <interface> mtu 1450` (common VPN fix)
4. TCP buffer tuning for high-latency links:
   `sysctl -w net.core.rmem_max=134217728`
   `sysctl -w net.core.wmem_max=134217728`
5. If congestion: identify and rate-limit offending traffic class with `tc`
6. Enable TCP fast open: `sysctl -w net.ipv4.tcp_fastopen=3`
7. Add retry logic with exponential backoff in the application as mitigation

**Prevention**
- Baseline network latency metrics between all service pairs
- Alert on p99 latency increase >50% vs baseline
- Implement circuit breakers for cross-service calls""",
    },

    # ── 13 ──────────────────────────────────────────────────────────────────
    {
        "title": "Application Thread Pool Exhaustion Runbook",
        "alert_type": "thread_pool_exhaustion",
        "content": """## Application Thread Pool Exhaustion

**Symptoms**: Requests queue up with no response, thread pool rejected execution exception, `RejectedExecutionException` in Java logs, Gunicorn/uWSGI returning 503, connection timeout at load balancer level.

**Common Root Causes**
- Downstream service (DB, API) responding slowly — threads waiting on I/O, exhausting pool
- Thread pool size too small for traffic volume
- Thread leak — tasks never completing due to hung connections or deadlock
- Slow database queries holding threads for 30–60 seconds each
- External API calls without timeout — threads hung indefinitely

**Diagnosis Steps**
1. Java: thread dump via `jstack <pid>` or `jcmd <pid> Thread.print`
   Count states: `grep "java.lang.Thread.State" <dump.txt | sort | uniq -c`
   Look for: many threads in `WAITING` on same lock, `BLOCKED`, or `TIMED_WAITING` on socket read
2. Python: `py-spy dump --pid <pid>` for stack traces of all threads
3. Check active thread count: `ps -L -p <pid> | wc -l`
4. Check queue depth metric if instrumented (`ThreadPoolExecutor.getQueue().size()`)
5. Identify the blocking call: most threads waiting on same method → that's the bottleneck
6. Check downstream response times: application logs or APM traces

**Remediation Actions**
1. Immediate: increase thread pool size temporarily (config change + restart)
   Java: `ThreadPoolExecutor` `maxPoolSize`, Spring `server.tomcat.threads.max`
   Python: Gunicorn `--workers`, uWSGI `--threads`
2. Set timeouts on all outbound calls — never allow indefinite blocking:
   `RestTemplate.setConnectTimeout(5000)`, `socket.settimeout(10)`, `httpx.timeout(10)`
3. Circuit breaker: if downstream fails repeatedly, fast-fail rather than holding threads
4. Identify and kill hung threads: `jcmd <pid> Thread.print` then `kill -3 <pid>` to force interrupt
5. Separate thread pools: use dedicated pools for each downstream dependency
6. Async I/O: convert blocking calls to async (CompletableFuture, asyncio, reactive)

**Prevention**
- Never make blocking calls without a timeout
- Monitor thread pool queue depth — alert when >50% full
- Chaos engineering: inject downstream latency to measure pool exhaustion behaviour""",
    },

    # ── 14 ──────────────────────────────────────────────────────────────────
    {
        "title": "Swap Exhaustion and Memory Pressure Runbook",
        "alert_type": "swap_exhaustion",
        "content": """## Swap Exhaustion and Memory Pressure

**Symptoms**: System severely degraded — everything 10–100× slower, `vmstat` shows `si`/`so` (swap in/out) >100MB/s, `free -h` shows swap nearly full, `dmesg` shows "swap space low", processes unresponsive.

**Common Root Causes**
- Total memory (RAM + swap) insufficient for running workloads
- Memory leak filled RAM and is now consuming swap
- Too many processes/containers scheduled on the same host
- Swap too small — system relied on swap and it ran out
- Kernel memory overcommit allowing more allocation than available

**Diagnosis Steps**
1. Immediate state: `free -h` — check RAM free and swap used
2. Swap activity rate: `vmstat 1 10` — `si` = swap in (reads from swap), `so` = swap out (writes to swap). Both >0 = thrashing
3. Top swap consumers: `for f in /proc/*/status; do awk '/VmSwap/{print $2, FILENAME}' $f; done | sort -rn | head -10`
4. Overall memory budget: `smem -s swap -r | head -15`
5. Check for OOM kills: `dmesg -T | grep -i killed | tail -20`
6. Identify memory growth: `watch -n 2 "free -h && ps aux --sort=-%mem | head -5"`

**Remediation Actions**
1. Immediate: identify and kill the largest non-critical memory consumer to free RAM
2. Force swap reclaim: `swapoff -a && swapon -a` (moves swap contents to RAM — only if RAM has room)
3. Drop page cache (safe): `echo 3 > /proc/sys/vm/drop_caches` — frees clean cache
4. Restart memory-leaking service to reclaim its heap
5. Migrate containers/processes to less-loaded hosts
6. Increase swap size as emergency measure: `fallocate -l 8G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile`
7. Set `vm.swappiness=10` to make kernel prefer RAM over swap: `sysctl -w vm.swappiness=10`

**Prevention**
- Alert at 50% swap usage — before performance degrades
- Size hosts so RAM alone handles peak load (swap = emergency only)
- Set hard memory limits per container/cgroup
- `vm.overcommit_memory=2` prevents over-allocation on critical hosts""",
    },

    # ── 15 ──────────────────────────────────────────────────────────────────
    {
        "title": "Kubernetes Pod Pending / Scheduling Failure Runbook",
        "alert_type": "k8s_pod_pending",
        "content": """## Kubernetes Pod Pending / Scheduling Failure

**Symptoms**: Pod stuck in `Pending` state for >2 minutes, `kubectl describe pod` shows `FailedScheduling` event, new deployments not rolling out, horizontal auto-scaler unable to provision capacity.

**Common Root Causes**
- Insufficient CPU or memory on all nodes — pod requests exceed available
- Node selector or affinity rule that no node satisfies
- Taint on all nodes that pod doesn't tolerate
- PVC (PersistentVolumeClaim) cannot be bound — no matching PV or storage class
- Image pull failing (bad credentials, image doesn't exist, registry unreachable)
- Resource quota in namespace exceeded
- Too many pods — node at pod density limit (`max-pods` kubelet flag)

**Diagnosis Steps**
1. Describe the pending pod: `kubectl describe pod <pod> -n <namespace>` — read Events section
2. Check node capacity: `kubectl describe nodes | grep -A 5 "Allocated resources"`
3. Check node availability: `kubectl get nodes` — any NotReady?
4. Check resource quota: `kubectl describe resourcequota -n <namespace>`
5. Check PVC status: `kubectl get pvc -n <namespace>` — is it Bound or Pending?
6. Check image pull errors: `kubectl describe pod <pod> | grep "Failed to pull"`
7. View scheduler events: `kubectl get events -n <namespace> --sort-by='.lastTimestamp' | tail -20`

**Remediation Actions**
1. If insufficient resources: scale node group up (cloud autoscaler or manual node add)
2. Temporarily reduce pod resource requests if they are over-provisioned: `kubectl set resources deployment <name> --requests=cpu=100m,memory=256Mi`
3. If node selector/affinity too strict: relax `nodeSelector` or `affinity` rules
4. If taint: add toleration to pod spec or remove taint from node: `kubectl taint node <node> <key>-`
5. If PVC pending: check StorageClass, create PV manually, or fix storage provisioner
6. If image pull: `kubectl create secret docker-registry regcred --docker-server=...` and reference in pod spec
7. If quota exceeded: increase quota `kubectl edit resourcequota -n <namespace>` or clean up unused resources

**Prevention**
- Enable cluster autoscaler with appropriate min/max node counts
- Set resource requests AND limits on all pods (required for scheduling to work correctly)
- Monitor namespace resource quota utilisation — alert at 80%
- Use PodDisruptionBudgets to prevent scheduling failures during node maintenance""",
    },

    # ── 16 ──────────────────────────────────────────────────────────────────
    {
        "title": "Elasticsearch / OpenSearch Cluster Health Red / Yellow Runbook",
        "alert_type": "elasticsearch_health",
        "content": """## Elasticsearch / OpenSearch Cluster Health Red / Yellow

**Symptoms**: Cluster health RED (some primary shards unassigned — data loss risk) or YELLOW (replica shards unassigned — no redundancy), indexing requests rejected with 429, search latency >5s.

**Common Root Causes**
- Node left the cluster (crash, network partition, OOM kill)
- Shard allocation disabled manually (`cluster.routing.allocation.enable = none`)
- Disk watermark exceeded — Elasticsearch stops allocating shards to protect disk
- JVM heap pressure — frequent Full GC causing node to appear unresponsive
- Too many shards for available nodes (over-sharding)
- Index read-only mode triggered by disk watermark (`index.blocks.read_only_allow_delete = true`)

**Diagnosis Steps**
1. Cluster health: `GET /_cluster/health?pretty`
2. Unassigned shards: `GET /_cat/shards?v&h=index,shard,prirep,state,node,reason | grep UNASSIGNED`
3. Allocation explain: `POST /_cluster/allocation/explain {"index":"<index>","shard":0,"primary":true}`
4. Node stats: `GET /_cat/nodes?v&h=name,heap.percent,disk.used_percent,cpu,load_1m`
5. Check disk watermarks: `GET /_cluster/settings?include_defaults=true | grep watermark`
6. Check for read-only indexes: `GET /_cat/indices?v | grep -v green`

**Remediation Actions**
1. Re-enable shard allocation if disabled: `PUT /_cluster/settings {"transient":{"cluster.routing.allocation.enable":"all"}}`
2. Remove read-only block from index: `PUT /<index>/_settings {"index.blocks.read_only_allow_delete":null}`
3. Increase disk watermark temporarily: `PUT /_cluster/settings {"transient":{"cluster.routing.disk.watermark.low":"90%","cluster.routing.disk.watermark.high":"95%"}}`
4. Force shard reallocation: `POST /_cluster/reroute?retry_failed=true`
5. If node down: restart it and allow replication to catch up (may take minutes for large indexes)
6. Clear old indexes to free disk: `DELETE /<old-index>` after confirming data is not needed
7. Reduce JVM heap pressure: restart node with `-Xmx` set to 50% of RAM, max 32GB

**Prevention**
- Alert when cluster health is not GREEN
- Set disk watermarks: low=75%, high=85%, flood_stage=90%
- ILM (Index Lifecycle Management) to automatically roll over and delete old indexes
- Never allocate >50% of RAM to JVM heap on Elasticsearch nodes""",
    },
]


async def embed(client: AsyncOpenAI, text: str) -> list[float]:
    resp = await client.embeddings.create(input=text, model=EMBEDDING_MODEL)
    return resp.data[0].embedding


def vec_literal(v: list[float]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


async def main():
    engine = create_async_engine(DATABASE_URL)
    client = AsyncOpenAI(api_key=OPENAI_API_KEY)

    # Find which titles already exist so we can skip them
    async with AsyncSession(engine) as session:
        rows = await session.execute(text("SELECT title FROM troubleshooting_knowledge_base"))
        existing = {r[0] for r in rows.fetchall()}

    to_insert = [a for a in ARTICLES if a["title"] not in existing]
    print(f"Existing articles: {len(existing)}  |  To insert: {len(to_insert)}")

    for i, article in enumerate(to_insert, 1):
        print(f"  [{i}/{len(to_insert)}] Embedding: {article['title']}")
        embed_text = f"{article['title']} {article['alert_type']} {article['content']}"
        embedding = await embed(client, embed_text)

        async with AsyncSession(engine) as session:
            await session.execute(
                text(
                    "INSERT INTO troubleshooting_knowledge_base "
                    "  (title, content, alert_type, embedding) "
                    "VALUES "
                    "  (:title, :content, :alert_type, CAST(:embedding AS vector))"
                ),
                {
                    "title": article["title"],
                    "content": article["content"],
                    "alert_type": article["alert_type"],
                    "embedding": vec_literal(embedding),
                },
            )
            await session.commit()
        print(f"       ✓ inserted")

    print(f"\nDone. Total articles in DB: {len(existing) + len(to_insert)}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
