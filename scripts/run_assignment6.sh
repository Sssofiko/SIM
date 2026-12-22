#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -s .env ]]; then
  python3 scripts/create_env.py
fi

k=(kubectl --context=sim-project)
minikube start -p sim-project --driver=docker --cpus=3 --memory=4096 --keep-context
docker build -q -t sim-api:6 -f backend/Dockerfile .
docker build -q -t sim-frontend:6 frontend
minikube image load -p sim-project --overwrite=true sim-api:6
minikube image load -p sim-project --overwrite=true sim-frontend:6
"${k[@]}" create namespace sim-project --dry-run=client -o yaml | "${k[@]}" apply -f - >/dev/null
awk '/^(POSTGRES_DB|POSTGRES_USER|POSTGRES_PASSWORD|RABBITMQ_USER|RABBITMQ_PASSWORD)=/' .env |
  "${k[@]}" create secret generic sim-env --from-env-file=/dev/stdin -n sim-project --dry-run=client -o yaml |
  "${k[@]}" apply -f - >/dev/null
"${k[@]}" apply -f infrastructure/k8s/assignment6.yaml
"${k[@]}" rollout restart -n sim-project statefulset/sim-api deployment/worker deployment/frontend deployment/api-haproxy
for resource in deployment/postgres deployment/rabbitmq statefulset/sim-api deployment/api-haproxy deployment/frontend deployment/worker; do
  "${k[@]}" rollout status -n sim-project "$resource" --timeout=180s
done
"${k[@]}" get pods -n sim-project

echo 'Откройте http://127.0.0.1:18080 после команды:'
echo 'kubectl --context=sim-project -n sim-project port-forward service/frontend 18080:80'
