#!/usr/bin/env bash
# Download all job logs from S3 into ./backups/<timestamp>/ and tar them.
# Works with LocalStack (default) or real AWS (set AWS_ENDPOINT_URL="" and use real creds).
# Usage: ./scripts/backup_logs.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] && set -a && . ./.env && set +a
BUCKET="${S3_BUCKET:-cloudsim-logs}"
ENDPOINT="${AWS_ENDPOINT_URL:-}"
# Inside .env the endpoint points at the compose hostname; from the host use localhost.
ENDPOINT="${ENDPOINT/localstack/localhost}"

STAMP=$(date +%Y%m%d-%H%M%S)
DEST="backups/${STAMP}"
mkdir -p "$DEST"

ARGS=()
[ -n "$ENDPOINT" ] && ARGS+=(--endpoint-url "$ENDPOINT")

aws "${ARGS[@]}" s3 sync "s3://${BUCKET}/logs/" "$DEST/" --only-show-errors
tar -czf "backups/logs-${STAMP}.tar.gz" -C backups "${STAMP}"
echo "Backup written to backups/logs-${STAMP}.tar.gz ($(ls "$DEST" | wc -l) files)"
