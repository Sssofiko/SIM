#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
seminar6/tools/kube.sh kubectl patch hpa web --type=merge -p '{"spec":{"maxReplicas":10}}'
seminar6/tools/kube.sh kubectl patch deployment web --type=json -p '[{"op":"replace","path":"/spec/strategy","value":{"type":"RollingUpdate","rollingUpdate":{"maxSurge":"25%","maxUnavailable":"25%"}}},{"op":"replace","path":"/spec/replicas","value":10},{"op":"replace","path":"/spec/template/spec/containers/0/resources","value":{"requests":{"cpu":"100m","memory":"128Mi"},"limits":{"cpu":"500m","memory":"256Mi"}}}]'
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/destinationrule.yaml
seminar6/tools/kube.sh kubectl rollout status deployment/web --timeout=180s
