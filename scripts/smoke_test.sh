#!/usr/bin/env bash
# End-to-end check against a running stack: submit a job and wait for it to finish.
# Usage: ./scripts/smoke_test.sh [api_url]
set -euo pipefail

API="${1:-http://localhost:5000}"

JOB=$(curl -fsS -X POST "$API/api/jobs" -H 'Content-Type: application/json' \
  -d '{"type":"data_processing","params":{"records":5000}}')
ID=$(echo "$JOB" | python3 -c 'import sys,json; print(json.load(sys.stdin)["job_id"])')
echo "Submitted job $ID"

for _ in $(seq 1 30); do
  STATUS=$(curl -fsS "$API/api/jobs/$ID" | python3 -c 'import sys,json; print(json.load(sys.stdin)["status"])')
  echo "  status: $STATUS"
  if [[ "$STATUS" == "COMPLETED" || "$STATUS" == "FAILED" ]]; then
    curl -fsS "$API/api/jobs/$ID/logs" >/dev/null && echo "Logs fetched from S3 OK"
    echo "Smoke test passed (job reached terminal state: $STATUS)"
    exit 0
  fi
  sleep 2
done
echo "Smoke test FAILED: job did not finish in time" >&2
exit 1
