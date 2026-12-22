from contextlib import asynccontextmanager
from datetime import datetime
import hashlib
import hmac
import logging
import os
import secrets
import socket
import time
from typing import Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from psycopg.types.json import Jsonb
import pika
import psycopg
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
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


Role = Literal["viewer", "editor", "admin"]


class UserCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9._-]{3,32}$")
    password: str = Field(min_length=12, max_length=128)
    role: Role


class UserPatch(BaseModel):
    role: Role | None = None
    active: bool | None = None


basic_auth = HTTPBasic(auto_error=False)


def security_enabled() -> bool:
    return os.environ.get("SIM_AUTH_REQUIRED") == "1"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 310000)
        return hmac.compare_digest(actual, bytes.fromhex(digest_hex))
    except (ValueError, TypeError):
        return False


def ensure_admin() -> None:
    username = os.environ.get("SIM_ADMIN_USER", "admin")
    password = os.environ.get("SIM_ADMIN_PASSWORD", "")
    if len(password) < 12:
        raise RuntimeError("SIM_ADMIN_PASSWORD должен содержать не менее 12 символов")
    with connect() as db:
        db.execute(
            """INSERT INTO app_users (username, password_hash, role)
               VALUES (%s, %s, 'admin') ON CONFLICT (username) DO NOTHING""",
            (username, hash_password(password)),
        )


def current_user(credentials: HTTPBasicCredentials | None = Depends(basic_auth)) -> dict:
    if not security_enabled():
        return {"username": "anonymous", "role": "admin"}
    if credentials is None:
        raise HTTPException(status_code=401, detail="Требуется вход", headers={"WWW-Authenticate": "Basic"})
    try:
        with connect() as db:
            user = db.execute(
                "SELECT username, password_hash, role, active FROM app_users WHERE username = %s",
                (credentials.username,),
            ).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc
    if user is None or not user["active"] or not verify_password(credentials.password, user["password_hash"]):
        logger.warning("AUTH DENIED username=%s", credentials.username)
        raise HTTPException(status_code=401, detail="Неверные учётные данные", headers={"WWW-Authenticate": "Basic"})
    return {"username": user["username"], "role": user["role"]}


def require_roles(*roles: str):
    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            logger.warning("RBAC DENIED username=%s role=%s", user["username"], user["role"])
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        return user
    return check


can_view = require_roles("viewer", "editor", "admin")
can_edit = require_roles("editor", "admin")
can_admin = require_roles("admin")


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
HTTP_REQUESTS = Counter("sim_http_requests_total", "HTTP requests served by API", ["method", "route", "status"])
HTTP_DURATION = Histogram("sim_http_request_duration_seconds", "API request duration", ["method", "route"])
INCIDENT_WRITES = Counter("sim_incident_writes_total", "Incident changes", ["action"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    if security_enabled():
        ensure_admin()
    logger.info("Схема PostgreSQL готова")
    yield


app = FastAPI(title="Security Incident Manager", version="0.3.0", lifespan=lifespan)


@app.middleware("http")
async def identify_instance(request, call_next):
    response = await call_next(request)
    response.headers["X-API-Instance"] = socket.gethostname()
    return response


@app.middleware("http")
async def record_metrics(request, call_next):
    started = time.monotonic()
    code = 500
    try:
        response = await call_next(request)
        code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        HTTP_REQUESTS.labels(request.method, path, str(code)).inc()
        HTTP_DURATION.labels(request.method, path).observe(time.monotonic() - started)


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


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


@app.get("/api/auth/config")
def auth_config() -> dict[str, bool]:
    return {"required": security_enabled()}


@app.get("/api/auth/me")
def auth_me(user: dict = Depends(current_user)) -> dict:
    return user


@app.get("/api/users", dependencies=[Depends(can_admin)])
def list_users() -> list[dict]:
    if not security_enabled():
        raise HTTPException(status_code=404, detail="RBAC не включён")
    with connect() as db:
        return db.execute("SELECT username, role, active, created_at FROM app_users ORDER BY username").fetchall()


@app.post("/api/users", status_code=201, dependencies=[Depends(can_admin)])
def create_user(data: UserCreate) -> dict:
    if not security_enabled():
        raise HTTPException(status_code=404, detail="RBAC не включён")
    try:
        with connect() as db:
            row = db.execute(
                """INSERT INTO app_users (username, password_hash, role)
                   VALUES (%s, %s, %s) RETURNING username, role, active, created_at""",
                (data.username, hash_password(data.password), data.role),
            ).fetchone()
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="Пользователь уже существует") from exc
    return row


@app.patch("/api/users/{username}", dependencies=[Depends(can_admin)])
def update_user(username: str, data: UserPatch, actor: dict = Depends(can_admin)) -> dict:
    if not security_enabled():
        raise HTTPException(status_code=404, detail="RBAC не включён")
    updates = data.model_dump(exclude_unset=True)
    if not updates or any(value is None for value in updates.values()):
        raise HTTPException(status_code=422, detail="Укажите роль или активность")
    if username == actor["username"] and (updates.get("role", "admin") != "admin" or updates.get("active", True) is False):
        raise HTTPException(status_code=409, detail="Нельзя отключить или понизить свою учётную запись")
    assignments = ", ".join(f"{field} = %s" for field in updates)
    with connect() as db:
        row = db.execute(
            f"UPDATE app_users SET {assignments} WHERE username = %s RETURNING username, role, active, created_at",
            (*updates.values(), username),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return row


@app.post("/api/actions/hello", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(can_edit)])
def request_hello_action() -> dict[str, str]:
    try:
        task_id = enqueue_hello()
    except (pika.exceptions.AMQPError, OSError) as exc:
        logger.exception("Не удалось передать действие в RabbitMQ")
        raise HTTPException(status_code=503, detail="Брокер временно недоступен") from exc
    return {"task_id": task_id, "status": "queued"}


@app.get("/api/incidents", response_model=list[IncidentOut], dependencies=[Depends(can_view)])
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


@app.get("/api/incidents/{incident_id}", response_model=IncidentOut, dependencies=[Depends(can_view)])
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


@app.post("/api/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(can_edit)])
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
    INCIDENT_WRITES.labels("create").inc()
    dispatch_best_effort()
    return result


@app.patch("/api/incidents/{incident_id}", response_model=IncidentOut, dependencies=[Depends(can_edit)])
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
    INCIDENT_WRITES.labels("update").inc()
    dispatch_best_effort()
    return result


@app.delete("/api/incidents/{incident_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(can_admin)])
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
    INCIDENT_WRITES.labels("delete").inc()
    dispatch_best_effort()


@app.get("/api/audit", response_model=list[AuditOut], dependencies=[Depends(can_view)])
def list_audit():
    try:
        with connect() as db:
            return db.execute("SELECT * FROM audit_events ORDER BY processed_at DESC, id DESC LIMIT 100").fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL недоступен") from exc

