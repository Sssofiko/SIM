import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


SQL_DIR = Path(__file__).resolve().parent.parent / "database"


def connect() -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "postgres"),
        dbname=os.environ.get("POSTGRES_DB", "sim"),
        user=os.environ.get("POSTGRES_USER", "sim"),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        connect_timeout=3,
        row_factory=dict_row,
    )


def ensure_schema() -> None:
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(827301)")
        conn.execute((SQL_DIR / "init.sql").read_text(encoding="utf-8"))
        seeded = conn.execute("SELECT 1 FROM app_meta WHERE key = 'seed_v1'").fetchone()
        if not seeded:
            conn.execute((SQL_DIR / "seed.sql").read_text(encoding="utf-8"))

