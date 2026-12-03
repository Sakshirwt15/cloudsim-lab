#!/usr/bin/env bash
# Build all Docker images. Usage: ./scripts/build.sh [tag]
set -euo pipefail
cd "$(dirname "$0")/.."

TAG="${1:-latest}"
for svc in api worker frontend; do
  echo "==> Building cloudsim-${svc}:${TAG}"
  docker build -f "${svc}/Dockerfile" -t "cloudsim-${svc}:${TAG}" .
done
echo "All images built."
