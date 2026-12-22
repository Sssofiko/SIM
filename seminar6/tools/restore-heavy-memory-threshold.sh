#!/usr/bin/env bash
set -euo pipefail

backup=/private/tmp/sim-seminar6-kubelet-config-before-heavy.yaml
test -f "$backup"
docker cp "$backup" sim-seminar6:/var/lib/kubelet/config.yaml
docker exec sim-seminar6 systemctl restart kubelet
docker exec sim-seminar6 sha256sum /var/lib/kubelet/config.yaml
shasum -a 256 "$backup"
