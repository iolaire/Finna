#!/usr/bin/env bash
# Start the Finna server, replacing any server already listening on the port.
# Usage: scripts/serve.sh [port]     (default 8000)
set -euo pipefail
PORT="${1:-8000}"
cd "$(dirname "$0")/.."

pids="$(lsof -nP -tiTCP:"$PORT" -sTCP:LISTEN || true)"
for pid in $pids; do
  # Only stop Python/uvicorn processes, never an unrelated program on this port.
  if ps -o command= -p "$pid" | grep -qiE 'python|uvicorn'; then
    echo "Stopping existing server on :$PORT (pid $pid)"
    kill "$pid"
    for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done
  else
    echo "Port $PORT is used by a non-Python process (pid $pid); not stopping it." >&2
    exit 1
  fi
done

UVICORN=".venv/bin/uvicorn"
[ -x "$UVICORN" ] || UVICORN="uvicorn"
exec "$UVICORN" api.main:app --port "$PORT"
