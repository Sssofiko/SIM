from contextlib import asynccontextmanager
from datetime import datetime
import logging
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, status
from psycopg.types.json import Jsonb
import pika
import psycopg
from pydantic import BaseModel, Field

from . import cache
from .database import connect, ensure_schema
from .messaging import dispatch_pending, enqueue_hello


Category = Literal["access", "availability", "configuration", "other"]
Severity = Literal["low", "medium", "high", "critical"]
Status = Literal["new", "in_progress", "resolved"]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    category: Category
    severity: Severity


class IncidentPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    category: Category | None = None
    severity: Severity | None = None
    status: Status | None = None


class IncidentOut(IncidentCreate):
    id: int
    status: Status
    created_at: datetime
    updated_at: datetime


class AuditOut(BaseModel):
    id: int
    event_id: UUID
    incident_id: int
    event_type: str
    payload: dict
    processed_at: datetime


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    logger.info("Схема PostgreSQL готова")
    yield


app = FastAPI(title="Security Incident Manager", version="0.3.0", lifespan=lifespan)


def incident_json(row: dict) -> dict:
    return IncidentOut.model_validate(row).model_dump(mode="json")


def dispatch_best_effort() -> None:
    try:
        dispatch_pending()
    except (pika.exceptions.AMQPError, psycopg.Error, OSError):
        logger.exception("Публикация отложена: событие сохранено в outbox")


@app.get("/api/hello")
def hello() -> dict[str, str]:
    return {"message": "Hello from Security Incident Manager!"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "api"}


@app.get("/api/health/db")
def database_health() -> dict[str, str]:
    try:
        with connect() as db:
            db.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    return {"status": "ok", "service": "postgres"}


@app.post("/api/actions/hello", status_code=status.HTTP_202_ACCEPTED)
def request_hello_action() -> dict[str, str]:
    try:
        task_id = enqueue_hello()
    except (pika.exceptions.AMQPError, OSError) as exc:
        logger.exception("Не удалось передать действие в RabbitMQ")
        raise HTTPException(status_code=503, detail="Брокер временно недоступен") from exc
    return {"task_id": task_id, "status": "queued"}


@app.get("/api/incidents", response_model=list[IncidentOut])
def list_incidents():
    cached = cache.get(cache.LIST_KEY)
    if cached is not None:
        return cached
    try:
        with connect() as db:
            rows = db.execute("SELECT * FROM incidents ORDER BY created_at DESC, id DESC").fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    result = [incident_json(row) for row in rows]
    cache.put(cache.LIST_KEY, result)
    return result


@app.get("/api/incidents/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: int):
    key = cache.item_key(incident_id)
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        with connect() as db:
            row = db.execute("SELECT * FROM incidents WHERE id = %s", (incident_id,)).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Инцидент не найден")
    result = incident_json(row)
    cache.put(key, result)
    return result


@app.post("/api/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(data: IncidentCreate):
    try:
        with connect() as db:
            row = db.execute(
                """INSERT INTO incidents (title, description, category, severity)
                   VALUES (%s, %s, %s, %s) RETURNING *""",
                (data.title, data.description, data.category, data.severity),
            ).fetchone()
            result = incident_json(row)
            db.execute(
                "INSERT INTO outbox_events (id, incident_id, event_type, payload) VALUES (%s, %s, %s, %s)",
                (uuid4(), row["id"], "incident.created", Jsonb({"incident": result})),
            )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    cache.invalidate(row["id"])
    dispatch_best_effort()
    return result


@app.patch("/api/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(incident_id: int, data: IncidentPatch):
    updates = data.model_dump(exclude_unset=True)
    if not updates or any(value is None for value in updates.values()):
        raise HTTPException(status_code=422, detail="Укажите хотя бы одно непустое поле")
    try:
        with connect() as db:
            previous = db.execute("SELECT status FROM incidents WHERE id = %s FOR UPDATE", (incident_id,)).fetchone()
            if previous is None:
                raise HTTPException(status_code=404, detail="Инцидент не найден")
            assignments = ", ".join(f"{field} = %s" for field in updates)
            row = db.execute(
                f"UPDATE incidents SET {assignments}, updated_at = now() WHERE id = %s RETURNING *",
                (*updates.values(), incident_id),
            ).fetchone()
            result = incident_json(row)
            db.execute(
                "INSERT INTO outbox_events (id, incident_id, event_type, payload) VALUES (%s, %s, %s, %s)",
                (uuid4(), incident_id, "incident.updated", Jsonb({"incident": result, "previous_status": previous["status"]})),
            )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    cache.invalidate(incident_id)
    dispatch_best_effort()
    return result


@app.delete("/api/incidents/{incident_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_incident(incident_id: int):
    try:
        with connect() as db:
            row = db.execute("DELETE FROM incidents WHERE id = %s RETURNING *", (incident_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Инцидент не найден")
            db.execute(
                "INSERT INTO outbox_events (id, incident_id, event_type, payload) VALUES (%s, %s, %s, %s)",
                (uuid4(), incident_id, "incident.deleted", Jsonb({"incident": incident_json(row)})),
            )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    cache.invalidate(incident_id)
    dispatch_best_effort()


@app.get("/api/audit", response_model=list[AuditOut])
def list_audit():
    try:
        with connect() as db:
            return db.execute("SELECT * FROM audit_events ORDER BY processed_at DESC, id DESC LIMIT 100").fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc

