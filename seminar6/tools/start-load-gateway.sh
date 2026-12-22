#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
kube=seminar6/tools/kube.sh
node_port=$($kube kubectl get svc -n istio-system istio-ingressgateway -o jsonpath='{.spec.ports[?(@.port==80)].nodePort}')
if ! [[ "$node_port" =~ ^[0-9]+$ ]]; then
  echo "Could not get Istio ingress NodePort" >&2
  exit 1
fi

config="$project_dir/seminar6/haproxy-load-gateway.cfg"
cat > "$config" <<EOF
global
    maxconn 10000

defaults
    mode http
    timeout connect 3s
    timeout client 35s
    timeout server 35s

frontend local_load
    bind *:18080
    default_backend istio_gateway

backend istio_gateway
    server minikube sim-seminar6:$node_port
EOF

docker run -d --name sim-seminar6-load-gateway --network sim-seminar6 \
  -p 127.0.0.1:18080:18080 \
  -v "$config:/usr/local/etc/haproxy/haproxy.cfg:ro" \
  haproxy:3.2-alpine

printf 'Istio Gateway NodePort: %s\nLocal test URL: http://127.0.0.1:18080/\n' "$node_port"
