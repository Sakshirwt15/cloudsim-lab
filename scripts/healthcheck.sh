#!/usr/bin/env bash
# Poll the API readiness endpoint until it is ready or we time out.
# Usage: ./scripts/healthcheck.sh [url] [timeout_seconds]
set -euo pipefail

URL="${1:-http://localhost:5000/ready}"
TIMEOUT="${2:-90}"
START=$(date +%s)

echo "Waiting for ${URL} ..."
until curl -fsS "$URL" >/dev/null 2>&1; do
  if (( $(date +%s) - START > TIMEOUT )); then
    echo "FAILED: ${URL} not ready after ${TIMEOUT}s" >&2
    exit 1
  fi
  sleep 2
done
echo "OK: ${URL} is ready"
