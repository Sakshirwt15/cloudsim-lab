#!/usr/bin/env bash
# Start (or update) the whole stack with Docker Compose and wait until it is healthy.
# Usage: ./scripts/deploy.sh [up|down|logs]
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "No .env found, copying .env.example"; cp .env.example .env; }

case "${1:-up}" in
  up)
    docker compose up -d --build
    ./scripts/healthcheck.sh
    echo "Dashboard: http://localhost:8080   API: http://localhost:5000"
    ;;
  down) docker compose down ;;
  logs) docker compose logs -f --tail=100 ;;
  *) echo "Usage: $0 [up|down|logs]"; exit 1 ;;
esac
