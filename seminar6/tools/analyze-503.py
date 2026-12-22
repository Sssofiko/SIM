#!/usr/bin/env python3

import base64
from collections import Counter
import json
from math import ceil
from pathlib import Path
import statistics
import subprocess
import sys


source = Path(sys.argv[1])
process = subprocess.Popen(
    ["vegeta", "encode", "--to=json", str(source)],
    stdout=subprocess.PIPE,
    text=True,
)
codes = Counter()
latencies_503 = []
overloaded = 0
bodies = Counter()
assert process.stdout is not None
for line in process.stdout:
    result = json.loads(line)
    code = result["code"]
    codes[code] += 1
    if code == 503:
        latencies_503.append(result["latency"] / 1_000_000)
        headers = {key.lower(): value for key, value in result["headers"].items()}
        if "true" in [v.lower() for v in headers.get("x-envoy-overloaded", [])]:
            overloaded += 1
        body = base64.b64decode(result["body"]).decode("utf-8", errors="replace").strip()
        bodies[body] += 1
if process.wait() != 0:
    raise SystemExit("vegeta encode failed")
total = sum(codes.values())
success = codes[200] / total * 100 if total else 0
print(f"Total requests: {total}")
print(f"HTTP 200: {codes[200]}; HTTP 503: {codes[503]}; transport errors: {codes[0]}")
print(f"HTTP 200 success: {success:.6f}%")
print(f"503 with X-Envoy-Overloaded: true: {overloaded}")
if latencies_503:
    ordered = sorted(latencies_503)
    print(
        f"503 latency ms: min={ordered[0]:.3f}, median={statistics.median(ordered):.3f}, "
        f"p95={ordered[ceil(0.95 * len(ordered)) - 1]:.3f}, max={ordered[-1]:.3f}"
    )
for body, count in bodies.items():
    print(f"503 response body ({count}): {body}")
