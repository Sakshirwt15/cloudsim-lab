#!/usr/bin/env bash
# Deploy to a local minikube cluster (uses LocalStack inside the cluster, no AWS needed).
# Usage: ./scripts/k8s_deploy.sh [apply|delete]
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-apply}" in
  apply)
    command -v minikube >/dev/null || { echo "minikube not found"; exit 1; }
    minikube status >/dev/null 2>&1 || minikube start
    # Build images straight into minikube's Docker daemon (no registry needed)
    eval "$(minikube docker-env)"
    ./scripts/build.sh
    kubectl apply -f k8s/namespace.yaml
    kubectl apply -f k8s/
    for d in localstack redis api worker frontend; do
      kubectl -n cloudsim rollout status deployment/$d --timeout=180s
    done
    echo
    kubectl -n cloudsim get pods
    echo
    echo "Open the dashboard with:  minikube service frontend -n cloudsim"
    ;;
  delete)
    kubectl delete namespace cloudsim --ignore-not-found
    ;;
  *) echo "Usage: $0 [apply|delete]"; exit 1 ;;
esac
