import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parent.parent
URL = os.environ.get("SIM_HA_BASE_URL", "http://127.0.0.1:8081")


def compose(*args: str) -> str:
    result = subprocess.run(["docker", "compose", "-f", "compose.ha.yaml", *args], cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
    return result.stdout.strip()


def main() -> None:
    incident_id = None
    stopped = False
    with httpx.Client(base_url=URL, timeout=10) as client:
        try:
            compose("stop", "redis")
            stopped = True
            response = client.get("/api/incidents")
            assert response.status_code == 200, response.text[:200]
            assert len(response.json()) >= 2
            response = client.post("/api/incidents", json={
                "title": "Redis отказ " + uuid4().hex[:8],
                "description": "Вымышленная проверка чтения из БД без кеша.",
                "category": "availability", "severity": "low",
            })
            assert response.status_code == 201, response.text[:200]
            incident_id = response.json()["id"]
            assert client.get(f"/api/incidents/{incident_id}").status_code == 200
        finally:
            if stopped:
                compose("start", "redis")

        for _ in range(20):
            try:
                compose("exec", "-T", "redis", "redis-cli", "ping")
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise AssertionError("Redis не вернулся")
        assert client.get(f"/api/incidents/{incident_id}").status_code == 200
        key = compose("exec", "-T", "redis", "redis-cli", "--scan", "--pattern", f"incidents:item:{incident_id}:v1")
        assert key == f"incidents:item:{incident_id}:v1", f"Кеш не восстановился: {key!r}"
        response = client.delete(f"/api/incidents/{incident_id}")
        assert response.status_code == 204, response.text[:200]
        print(f"PASS: Redis stop -> PostgreSQL read/write -> Redis restart; incident_id={incident_id}")


if __name__ == "__main__":
    main()
