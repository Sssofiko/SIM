import json
import logging
from pathlib import Path
import signal
import sys
import time
from uuid import UUID

import pika
import psycopg
from prometheus_client import Counter, start_http_server
from psycopg.types.json import Jsonb

from .database import connect
from .messaging import EVENT_QUEUE, QUEUE_NAME, declare_event_queue, declare_hello_queue, dispatch_pending, open_connection


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
HEARTBEAT = Path("/tmp/sim-worker-heartbeat")
EVENT_TYPES = {"incident.created", "incident.updated", "incident.deleted"}
WORKER_EVENTS = Counter("sim_worker_events_total", "Worker event handling", ["type", "result"])
for event_type in EVENT_TYPES:
    for result in ("processed", "duplicate"):
        WORKER_EVENTS.labels(event_type, result)


def process_message(channel, method, properties, body: bytes) -> None:
    try:
        task = json.loads(body)
        if not isinstance(task, dict) or task.get("action") != "hello" or not isinstance(task.get("task_id"), str):
            raise ValueError("Неизвестное действие")
    except (ValueError, TypeError) as exc:
        logger.warning("Некорректное демонстрационное сообщение: %s", exc)
        channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
        return

    logger.info("Действие hello выполнено; task_id=%s", task["task_id"])
    channel.basic_ack(delivery_tag=method.delivery_tag)


def process_event(channel, method, properties, body: bytes) -> None:
    try:
        event = json.loads(body)
        if not isinstance(event, dict) or event.get("event_type") not in EVENT_TYPES:
            raise ValueError("Неизвестный тип события")
        if not isinstance(event.get("event_id"), str):
            raise ValueError("Отсутствует event_id")
        event_id = UUID(event["event_id"])
        incident_id = int(event["incident_id"])
        payload = event["payload"]
        if not isinstance(payload, dict):
            raise ValueError("Некорректные данные события")
    except (ValueError, TypeError, KeyError) as exc:
        logger.warning("Некорректное событие: %s", exc)
        channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
        return

    try:
        with connect() as db:
            result = db.execute(
                """INSERT INTO audit_events (event_id, incident_id, event_type, payload)
                   VALUES (%s, %s, %s, %s) ON CONFLICT (event_id) DO NOTHING RETURNING id""",
                (event_id, incident_id, event["event_type"], Jsonb(payload)),
            ).fetchone()
    except psycopg.Error as exc:
        logger.warning("Аудит недоступен, сообщение будет доставлено повторно: %s", exc)
        time.sleep(1)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return

    if result is None:
        logger.info("EVENT DUPLICATE event_id=%s", event_id)
        WORKER_EVENTS.labels(event["event_type"], "duplicate").inc()
    else:
        logger.info("EVENT PROCESSED type=%s event_id=%s incident_id=%s", event["event_type"], event_id, incident_id)
        WORKER_EVENTS.labels(event["event_type"], "processed").inc()
    channel.basic_ack(delivery_tag=method.delivery_tag)


def run() -> None:
    start_http_server(8001, addr="0.0.0.0")
    def stop(_signum, _frame) -> None:
        logger.info("Worker получил SIGTERM и завершает текущий цикл")
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    while True:
        try:
            connection = open_connection()
            try:
                channel = connection.channel()
                declare_hello_queue(channel)
                declare_event_queue(channel)
                channel.basic_qos(prefetch_count=10)
                channel.basic_consume(queue=QUEUE_NAME, on_message_callback=process_message)
                channel.basic_consume(queue=EVENT_QUEUE, on_message_callback=process_event)
                logger.info("Worker ожидает сообщения из %s и %s", QUEUE_NAME, EVENT_QUEUE)
                while channel.is_open:
                    connection.process_data_events(time_limit=2)
                    HEARTBEAT.touch()
                    try:
                        dispatch_pending()
                    except (psycopg.Error, pika.exceptions.AMQPError, OSError) as exc:
                        logger.warning("Повтор публикации outbox пока не удался: %s", exc)
            finally:
                if connection.is_open:
                    connection.close()
        except (pika.exceptions.AMQPError, OSError) as exc:
            logger.warning("Соединение с RabbitMQ потеряно: %s; повтор через 3 с", exc)
            time.sleep(3)
        except Exception:
            logger.exception("Сбой worker при подключении или обработке; повтор через 3 с")
            time.sleep(3)


def check_health() -> int:
    if HEARTBEAT.exists() and time.time() - HEARTBEAT.stat().st_mtime < 15:
        return 0
    return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        raise SystemExit(check_health())
    run()

