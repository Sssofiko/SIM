#!/usr/bin/env bash
set -euo pipefail

current=/private/tmp/sim-seminar6-kubelet-config-current.yaml
backup=/private/tmp/sim-seminar6-kubelet-config-before-heavy.yaml
modified=/private/tmp/sim-seminar6-kubelet-config-heavy.yaml
docker cp sim-seminar6:/var/lib/kubelet/config.yaml "$current"
python3 - "$current" "$backup" "$modified" <<'PY'
from pathlib import Path
import re
import sys

current, backup, modified = map(Path, sys.argv[1:])
source = current.read_text()
if re.search(r"^evictionHard\s*:", source, re.MULTILINE):
    raise SystemExit("evictionHard уже задан; исходный config не перезаписан")
backup.write_text(source)
modified.write_text(source.rstrip() + "\nevictionHard:\n  memory.available: 4Gi\n")
PY
docker cp "$modified" sim-seminar6:/var/lib/kubelet/config.yaml
docker exec sim-seminar6 systemctl restart kubelet
printf 'Исходный config: %s\n' "$backup"
