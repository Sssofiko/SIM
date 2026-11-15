from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.worker import process_message


client = TestClient(app)


def test_hello_and_health():
    hello = client.get("/api/hello")
    assert hello.status_code == 200
    assert hello.json() == {"message": "Hello from Security Incident Manager!"}

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "api"}


def test_action_returns_broker_receipt():
    with patch("app.main.enqueue_hello", return_value="demo-task") as publish:
        response = client.post("/api/actions/hello")
    assert response.status_code == 202
    assert response.json() == {"task_id": "demo-task", "status": "queued"}
    publish.assert_called_once_with()


def test_action_reports_broker_failure():
    with patch("app.main.enqueue_hello", side_effect=OSError("broker unavailable")):
        response = client.post("/api/actions/hello")
    assert response.status_code == 503
    assert response.json() == {"detail": "Брокер временно недоступен"}


def test_worker_acknowledges_valid_message():
    channel = Mock()
    process_message(
        channel,
        SimpleNamespace(delivery_tag=42),
        None,
        b'{"task_id": "demo-task", "action": "hello"}',
    )
    channel.basic_ack.assert_called_once_with(delivery_tag=42)
    channel.basic_reject.assert_not_called()


def test_worker_rejects_unknown_action():
    channel = Mock()
    process_message(
        channel,
        SimpleNamespace(delivery_tag=42),
        None,
        b'{"task_id": "demo-task", "action": "unknown"}',
    )
    channel.basic_reject.assert_called_once_with(delivery_tag=42, requeue=False)
    channel.basic_ack.assert_not_called()


def test_worker_rejects_non_object_json():
    channel = Mock()
    process_message(channel, SimpleNamespace(delivery_tag=7), None, b'[]')
    channel.basic_reject.assert_called_once_with(delivery_tag=7, requeue=False)

