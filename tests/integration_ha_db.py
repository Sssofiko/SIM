import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parent.parent
URL = os.environ.get("SIM_HA_BASE_URL", "http://127.0.0.1:8081")


def compose(*args: str, timeout: int = 90) -> str:
    result = subprocess.run(
        ["docker", "compose", "-f", "compose.ha.yaml", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(f"docker compose {' '.join(args)}: {result.stderr[-500:]}")
    return result.stdout.strip()


def docker(*args: str, timeout: int = 90) -> str:
    result = subprocess.run(["docker", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"docker {' '.join(args)}: {result.stderr[-500:]}")
    return result.stdout.strip()


def role(node: str) -> str:
    script = "import json,urllib.request; print(json.load(urllib.request.urlopen('http://127.0.0.1:8008/patroni',timeout=2))['role'])"
    try:
        return compose("exec", "-T", node, "python3", "-c", script, timeout=15)
    except (RuntimeError, subprocess.TimeoutExpired):
        return "unavailable"


def wait_for(predicate, description: str, timeout: int = 90) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(1)
    raise AssertionError(f"Не дождались: {description}")


def request(client: httpx.Client, method: str, path: str, expected: int, **kwargs):
    response = client.request(method, path, **kwargs)
    assert response.status_code == expected, f"{method} {path}: {response.status_code} {response.text[:200]}"
    return response.json() if response.content else None


def main() -> None:
    initial = {node: role(node) for node in ("pg1", "pg2")}
    assert sorted(initial.values()) == ["primary", "replica"], initial
    old_primary = next(node for node, state in initial.items() if state == "primary")
    survivor = "pg2" if old_primary == "pg1" else "pg1"
    replication = compose("exec", "-T", "pg-tools", "psql", "-XAt", "-c", "SELECT state, sync_state FROM pg_stat_replication")
    assert "streaming" in replication, f"Репликация не активна: {replication!r}"

    created_ids: list[int] = []
    stopped = False
    policy_changed = False
    container_id = compose("ps", "-q", old_primary)
    assert container_id, f"Нет контейнера {old_primary}"
    with httpx.Client(base_url=URL, timeout=10) as client:
        request(client, "GET", "/api/health/db", 200)
        try:
            before = request(client, "POST", "/api/incidents", 201, json={
                "title": "HA до отказа " + uuid4().hex[:8],
                "description": "Вымышленная запись для проверки репликации.",
                "category": "availability", "severity": "low",
            })
            created_ids.append(before["id"])
            docker("update", "--restart=no", container_id)
            policy_changed = True
            started = time.monotonic()
            docker("kill", container_id)
            stopped = True

            def recovered() -> bool:
                if role(survivor) != "primary":
                    return False
                try:
                    return client.get("/api/health/db").status_code == 200
                except httpx.HTTPError:
                    return False

            wait_for(recovered, f"{survivor} стал primary и DB-health=200")
            recovery_seconds = round(time.monotonic() - started, 1)
            source_row = compose("exec", "-T", "pg-tools", "psql", "-XAt", "-c", f"SELECT id FROM incidents WHERE id={before['id']}")
            assert source_row == str(before["id"]), "Созданная до отказа запись не найдена после failover"
            updated = request(client, "PATCH", f"/api/incidents/{before['id']}", 200, json={"status": "in_progress"})
            assert updated["status"] == "in_progress"
            after = request(client, "POST", "/api/incidents", 201, json={
                "title": "HA после отказа " + uuid4().hex[:8],
                "description": "Вымышленная запись после переключения.",
                "category": "availability", "severity": "medium",
            })
            created_ids.append(after["id"])
            source_row = compose("exec", "-T", "pg-tools", "psql", "-XAt", "-c", f"SELECT id FROM incidents WHERE id={after['id']}")
            assert source_row == str(after["id"]), "Запись после failover не попала в новый primary"
            print(f"PASS: PostgreSQL {old_primary} -> {survivor}; данные до/после доступны; stop-to-health={recovery_seconds}s; replication={replication}")
        finally:
            if policy_changed:
                docker("update", "--restart=unless-stopped", container_id)
            if stopped:
                compose("start", old_primary)
                wait_for(lambda: role(old_primary) == "replica", f"{old_primary} вернулся как replica", timeout=90)
            for incident_id in created_ids:
                try:
                    client.delete(f"/api/incidents/{incident_id}")
                except httpx.HTTPError:
                    pass


if __name__ == "__main__":
    main()
