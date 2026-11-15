import json
import logging
import os
from uuid import uuid4

import pika

from .database import connect


QUEUE_NAME = os.environ.get("RABBITMQ_HELLO_QUEUE", "demo.hello")
EVENT_QUEUE = "incident.events"
logger = logging.getLogger(__name__)


def connection_parameters() -> pika.ConnectionParameters | list[pika.ConnectionParameters]:
    credentials = pika.PlainCredentials(
        os.environ.get("RABBITMQ_USER", "sim"),
        os.environ.get("RABBITMQ_PASSWORD", ""),
    )
    hosts = [host.strip() for host in os.environ.get("RABBITMQ_HOSTS", os.environ.get("RABBITMQ_HOST", "rabbitmq")).split(",") if host.strip()]
    if not hosts:
        raise ValueError("Не задан ни один узел RabbitMQ")
    parameters = [
        pika.ConnectionParameters(
            host=host,
            credentials=credentials,
            connection_attempts=1,
            socket_timeout=3,
            blocked_connection_timeout=3,
            heartbeat=10,
        )
        for host in hosts
    ]
    return parameters if len(parameters) > 1 else parameters[0]


def open_connection() -> pika.BlockingConnection:
    configured = connection_parameters()
    parameters = configured if isinstance(configured, list) else [configured]
    last_error: Exception | None = None
    for candidate in parameters:
        try:
            return pika.BlockingConnection(candidate)
        except (pika.exceptions.AMQPError, OSError) as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


def event_queue_arguments() -> dict | None:
    if os.environ.get("RABBITMQ_QUEUE_TYPE", "classic") == "quorum":
        arguments = {"x-queue-type": "quorum"}
        if os.environ.get("RABBITMQ_QUORUM_SIZE"):
            arguments["x-quorum-initial-group-size"] = int(os.environ["RABBITMQ_QUORUM_SIZE"])
        return arguments
    return None


def declare_event_queue(channel) -> None:
    channel.queue_declare(queue=EVENT_QUEUE, durable=True, arguments=event_queue_arguments())


def declare_hello_queue(channel) -> None:
    channel.queue_declare(queue=QUEUE_NAME, durable=True, arguments=event_queue_arguments())


def enqueue_hello() -> str:
    task_id = str(uuid4())
    connection = open_connection()
    try:
        channel = connection.channel()
        declare_hello_queue(channel)
        channel.confirm_delivery()
        channel.basic_publish(
            exchange="",
            routing_key=QUEUE_NAME,
            body=json.dumps({"task_id": task_id, "action": "hello"}).encode("utf-8"),
            properties=pika.BasicProperties(
                content_type="application/json", delivery_mode=pika.DeliveryMode.Persistent
            ),
            mandatory=True,
        )
    finally:
        connection.close()
    return task_id


def dispatch_pending(limit: int = 20) -> int:
    with connect() as db:
        rows = db.execute(
            """SELECT id, incident_id, event_type, payload
               FROM outbox_events WHERE published_at IS NULL
               ORDER BY created_at, id LIMIT %s FOR UPDATE SKIP LOCKED""",
            (limit,),
        ).fetchall()
        if not rows:
            return 0

        connection = open_connection()
        try:
            channel = connection.channel()
            declare_event_queue(channel)
            channel.confirm_delivery()
            for row in rows:
                message = {
                    "event_id": str(row["id"]),
                    "incident_id": row["incident_id"],
                    "event_type": row["event_type"],
                    "payload": row["payload"],
                }
                channel.basic_publish(
                    exchange="",
                    routing_key=EVENT_QUEUE,
                    body=json.dumps(message, ensure_ascii=False).encode("utf-8"),
                    properties=pika.BasicProperties(
                        content_type="application/json",
                        delivery_mode=pika.DeliveryMode.Persistent,
                        message_id=message["event_id"],
                    ),
                    mandatory=True,
                )
                db.execute("UPDATE outbox_events SET published_at = now() WHERE id = %s", (row["id"],))
                logger.info("EVENT PUBLISHED type=%s event_id=%s", row["event_type"], row["id"])
        finally:
            if connection.is_open:
                connection.close()
    return len(rows)

