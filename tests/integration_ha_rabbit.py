import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parent.parent
URL = os.environ.get("SIM_HA_BASE_URL", "http://127.0.0.1:8081")


def command(*parts: str, timeout: int = 60) -> str:
    result = subprocess.run(parts, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{' '.join(parts[:4])}: {result.stderr[-500:]}")
    return result.stdout.strip()


def compose(*parts: str, timeout: int = 60) -> str:
    return command("docker", "compose", "-f", "compose.ha.yaml", *parts, timeout=timeout)


def queue_leader(node: str) -> str | None:
    try:
        status = compose("exec", "-T", node, "rabbitmq-queues", "quorum_status", "incident.events", timeout=20)
    except (RuntimeError, subprocess.TimeoutExpired):
        return None
    leaders = re.findall(r"rabbit@(rabbit[123]).*?\bleader\b", status)
    members = set(re.findall(r"rabbit@(rabbit[123]).*?\b(?:leader|follower)\b", status))
    if len(leaders) != 1 or len(members) < 2:
        return None
    return leaders[0]


def wait_for(predicate, description: str, timeout: int = 90) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(1)
    raise AssertionError(f"Не дождались: {description}")


def wait_audit(client: httpx.Client, incident_id: int) -> None:
    def audit_present() -> bool:
        try:
            response = client.get("/api/audit")
            return response.status_code == 200 and any(
                event["incident_id"] == incident_id and event["event_type"] == "incident.created"
                for event in response.json()
            )
        except httpx.HTTPError:
            return False
    wait_for(audit_present, f"incident.created в журнале для #{incident_id}")


def create(client: httpx.Client, label: str) -> int:
    response = client.post("/api/incidents", json={
        "title": label + " " + uuid4().hex[:8],
        "description": "Вымышленная проверка quorum queue.",
        "category": "availability", "severity": "low",
    })
    assert response.status_code == 201, f"POST: {response.status_code} {response.text[:200]}"
    return response.json()["id"]


def main() -> None:
    status = compose("exec", "-T", "rabbit1", "rabbitmqctl", "cluster_status")
    for node in ("rabbit@rabbit1", "rabbit@rabbit2", "rabbit@rabbit3"):
        assert status.count(node) >= 2, f"Узел не виден среди работающих: {node}"
    queue_type = compose("exec", "-T", "rabbit1", "rabbitmqctl", "list_queues", "name", "type")
    assert "incident.events\tquorum" in queue_type, queue_type
    old_leader = queue_leader("rabbit1")
    assert old_leader is not None, "Нет единственного лидера quorum queue"
    survivor = "rabbit2" if old_leader != "rabbit2" else "rabbit3"
    container_id = compose("ps", "-q", old_leader)
    assert container_id
    created_ids: list[int] = []
    policy_changed = False
    stopped = False
    with httpx.Client(base_url=URL, timeout=20) as client:
        try:
            first_id = create(client, "Rabbit до отказа")
            created_ids.append(first_id)
            wait_audit(client, first_id)
            command("docker", "update", "--restart=no", container_id)
            policy_changed = True
            started = time.monotonic()
            command("docker", "kill", container_id)
            stopped = True

            new_leader = None
            def elected() -> bool:
                nonlocal new_leader
                new_leader = queue_leader(survivor)
                return new_leader is not None and new_leader != old_leader
            wait_for(elected, "новый лидер incident.events")
            election_seconds = round(time.monotonic() - started, 1)
            second_id = create(client, "Rabbit после отказа")
            created_ids.append(second_id)
            wait_audit(client, second_id)
            action = client.post("/api/actions/hello")
            assert action.status_code == 202, f"hello: {action.status_code} {action.text[:200]}"
            task_id = action.json()["task_id"]
            wait_for(lambda: task_id in compose("logs", "--since", "2m", "worker"), "hello обработан после смены лидера")
            recovery_seconds = round(time.monotonic() - started, 1)
            print(f"PASS: quorum queue {old_leader} -> {new_leader}; инцидент и hello обработаны после SIGKILL; leader-election={election_seconds}s; kill-to-audit-and-hello={recovery_seconds}s")
        finally:
            if policy_changed:
                command("docker", "update", "--restart=unless-stopped", container_id)
            if stopped:
                compose("start", old_leader)
                wait_for(lambda: queue_leader(old_leader) is not None, f"{old_leader} вернулся в кластер")
            for incident_id in created_ids:
                try:
                    client.delete(f"/api/incidents/{incident_id}")
                except httpx.HTTPError:
                    pass


if __name__ == "__main__":
    main()
