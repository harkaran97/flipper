#!/bin/sh
# Container entrypoint (railway.toml startCommand). Logs every step so a
# failed deploy shows where startup stopped, and bounds the migration step so
# a lock or hang becomes a visible error instead of a silent health-check miss.
set -u

echo "[BOOT] $(date -u +%Y-%m-%dT%H:%M:%SZ) container starting, PORT=${PORT:-8000}"

echo "[BOOT] running migrations (alembic upgrade head, 90s limit)"
timeout 90 alembic upgrade head
status=$?
if [ "$status" -ne 0 ]; then
    echo "[BOOT] migrations FAILED (exit $status; 124 = timed out) — not starting the app"
    exit 1
fi
echo "[BOOT] migrations done"

echo "[BOOT] starting uvicorn"
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
