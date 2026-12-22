import os
from pathlib import Path
from shutil import which
import subprocess
import time
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parent.parent
DOCKER = which("docker") or "/Applications/Docker.app/Contents/Resources/bin/docker"
BASE_URL = os.environ.get("SIM_BASE_URL", "http://127.0.0.1:8080")


def compose_files() -> list[str]:
    probe = subprocess.run(
        [DOCKER, "compose", "-f", "compose.yaml", "-f", "compose.firewall.yaml", "ps", "-q", "firewall_worker"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return ["-f", "compose.yaml", "-f", "compose.firewall.yaml"] if probe.stdout.strip() else ["-f", "compose.yaml"]


COMPOSE_FILES = compose_files()


def compose(*args: str) -> str:
    environment = os.environ.copy()
    environment["PATH"] = str(Path(DOCKER).parent) + os.pathsep + environment.get("PATH", "")
    result = subprocess.run(
        [DOCKER, "compose", *COMPOSE_FILES, *args], cwd=ROOT, env=environment,
        check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def pending_count(incident_id: int) -> int:
    sql = f"SELECT count(*) FROM outbox_events WHERE incident_id = {incident_id} AND published_at IS NULL"
    command = f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "{sql}"'
    return int(compose("exec", "-T", "postgres", "sh", "-c", command))


def wait_for_audit(client: httpx.Client, incident_id: int, event_type: str) -> None:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        response = client.get("/api/audit")
        response.raise_for_status()
        if any(item["incident_id"] == incident_id and item["event_type"] == event_type for item in response.json()):
            return
        time.sleep(0.5)
    raise AssertionError(f"Событие {event_type} не обработано для #{incident_id}")


def main() -> None:
    incident_id = None
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        try:
            compose("stop", "rabbitmq")
            response = client.post("/api/incidents", json={
                "title": "Учебный отказ брокера " + uuid4().hex[:8],
                "description": "Вымышленный инцидент для проверки сохранения события в outbox.",
                "category": "other", "severity": "low",
            })
            assert response.status_code == 201, response.text[:200]
            incident_id = response.json()["id"]
            assert pending_count(incident_id) == 1, "Событие не осталось в outbox"
        finally:
            compose("up", "-d", "rabbitmq")

        try:
            wait_for_audit(client, incident_id, "incident.created")
            assert pending_count(incident_id) == 0, "Outbox не помечен опубликованным"
            print(f"PASS: событие #{incident_id} пережило отказ RabbitMQ и было обработано после восстановления")
        finally:
            if incident_id is not None:
                response = client.delete(f"/api/incidents/{incident_id}")
                assert response.status_code == 204, response.text[:200]
                wait_for_audit(client, incident_id, "incident.deleted")


if __name__ == "__main__":
    main()
