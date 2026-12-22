import os
import time
from uuid import uuid4

import httpx


BASE_URL = os.environ.get("SIM_BASE_URL", "http://127.0.0.1:8080")


def expect(response: httpx.Response, status: int) -> dict | list | None:
    assert response.status_code == status, f"{response.request.method} {response.request.url}: {response.status_code} {response.text[:200]}"
    return response.json() if response.content else None


def wait_for_events(client: httpx.Client, incident_id: int, expected: set[str]) -> list[dict]:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        events = expect(client.get("/api/audit"), 200)
        matching = [event for event in events if event["incident_id"] == incident_id]
        if expected.issubset({event["event_type"] for event in matching}):
            return matching
        time.sleep(0.5)
    raise AssertionError(f"События {expected} не появились в аудите для #{incident_id}")


def main() -> None:
    title = "Тестовый инцидент " + uuid4().hex[:8]
    incident_id = None
    deleted = False
    auth = None
    if os.environ.get("SIM_ADMIN_USER") and os.environ.get("SIM_ADMIN_PASSWORD"):
        auth = (os.environ["SIM_ADMIN_USER"], os.environ["SIM_ADMIN_PASSWORD"])
    with httpx.Client(base_url=BASE_URL, timeout=10, auth=auth) as client:
        expect(client.get("/api/health/db"), 200)
        try:
            created = expect(client.post("/api/incidents", json={
                "title": title,
                "description": "Полностью вымышленный сценарий интеграционной проверки.",
                "category": "availability",
                "severity": "high",
            }), 201)
            incident_id = created["id"]
            assert created["status"] == "new"

            first = expect(client.get(f"/api/incidents/{incident_id}"), 200)
            second = expect(client.get(f"/api/incidents/{incident_id}"), 200)
            assert first == second == created
            assert any(item["id"] == incident_id for item in expect(client.get("/api/incidents"), 200))

            updated = expect(client.patch(f"/api/incidents/{incident_id}", json={
                "status": "in_progress",
                "severity": "critical",
            }), 200)
            assert updated["status"] == "in_progress" and updated["severity"] == "critical"
            assert expect(client.get(f"/api/incidents/{incident_id}"), 200)["status"] == "in_progress"
            wait_for_events(client, incident_id, {"incident.created", "incident.updated"})

            expect(client.delete(f"/api/incidents/{incident_id}"), 204)
            deleted = True
            expect(client.get(f"/api/incidents/{incident_id}"), 404)
            events = wait_for_events(client, incident_id, {"incident.created", "incident.updated", "incident.deleted"})
            assert len(events) == 3, f"Неожиданное число записей аудита: {len(events)}"
            print(f"PASS: CRUD, cache read/invalidation, broker→worker→audit; incident_id={incident_id}; events=3")
        finally:
            if incident_id is not None and not deleted:
                client.delete(f"/api/incidents/{incident_id}")


if __name__ == "__main__":
    main()
