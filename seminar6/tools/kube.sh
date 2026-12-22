#!/usr/bin/env bash
set -euo pipefail

export MINIKUBE_HOME=/private/tmp/sim-seminar6-minikube
export KUBECONFIG=/private/tmp/sim-seminar6-kubeconfig
exec "$@"
