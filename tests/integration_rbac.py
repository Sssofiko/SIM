import base64
import json
import os
import secrets
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(method, path, auth=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if auth:
        value = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        headers["Authorization"] = f"Basic {value}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request("http://127.0.0.1:8000" + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read()) if response.status != 204 else None
    except HTTPError as error:
        return error.code, None


def expect(actual, status):
    assert actual[0] == status, f"Ожидался HTTP {status}, получен {actual[0]}"
    return actual[1]


def wait_for_events(incident_id, expected):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        events = expect(call("GET", "/api/audit", admin), 200)
        found = {event["event_type"] for event in events if event["incident_id"] == incident_id}
        if expected <= found:
            return
        time.sleep(0.5)
    raise AssertionError(f"События {expected} не появились в журнале для #{incident_id}")


admin = (os.environ["SIM_ADMIN_USER"], os.environ["SIM_ADMIN_PASSWORD"])
suffix = secrets.token_hex(3)
viewer = (f"viewer-{suffix}", secrets.token_urlsafe(16))
editor = (f"editor-{suffix}", secrets.token_urlsafe(16))

expect(call("GET", "/api/incidents"), 401)
expect(call("POST", "/api/users", admin, {"username": viewer[0], "password": viewer[1], "role": "viewer"}), 201)
expect(call("POST", "/api/users", admin, {"username": editor[0], "password": editor[1], "role": "editor"}), 201)
expect(call("GET", "/api/incidents", viewer), 200)
expect(call("POST", "/api/incidents", viewer, {"title": "Проверка", "description": "Тест RBAC", "category": "other", "severity": "low"}), 403)
expect(call("GET", "/api/users", viewer), 403)
incident = expect(call("POST", "/api/incidents", editor, {"title": "Проверка RBAC", "description": "Вымышленный тест ролей", "category": "other", "severity": "low"}), 201)
incident_id = incident["id"]
expect(call("PATCH", f"/api/incidents/{incident_id}", editor, {"status": "in_progress"}), 200)
expect(call("DELETE", f"/api/incidents/{incident_id}", editor), 403)
expect(call("DELETE", f"/api/incidents/{incident_id}", admin), 204)
wait_for_events(incident_id, {"incident.created", "incident.updated", "incident.deleted"})
expect(call("PATCH", f"/api/users/{viewer[0]}", admin, {"role": "editor"}), 200)
promoted_incident = expect(call("POST", "/api/incidents", viewer, {"title": "Права изменены", "description": "Вымышленный тест ролей", "category": "other", "severity": "low"}), 201)
expect(call("DELETE", f"/api/incidents/{promoted_incident['id']}", admin), 204)
print("PASS: роли, CRUD, RabbitMQ, worker и журнал; три события обработки записаны")
