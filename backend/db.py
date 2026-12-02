"""SQLite storage layer for the swimming coach service."""
from __future__ import annotations

import os
import pathlib
import sqlite3
from contextlib import contextmanager

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
DB_PATH = pathlib.Path(os.environ.get("SWIM_DB", BASE_DIR / "data" / "swim.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS coaches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id       INTEGER UNIQUE,
    name        TEXT NOT NULL,
    username    TEXT,
    phone       TEXT,
    is_owner    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id    INTEGER NOT NULL REFERENCES coaches(id),
    tg_id       INTEGER UNIQUE,
    name        TEXT NOT NULL,
    phone       TEXT,
    note        TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS packages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    lessons_total INTEGER NOT NULL,
    price         REAL NOT NULL DEFAULT 0,
    purchased_at  TEXT NOT NULL,
    note          TEXT
);

-- Remaining lessons are always derived from this journal, never stored as a counter.
CREATE TABLE IF NOT EXISTS ledger (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    delta       INTEGER NOT NULL,
    kind        TEXT NOT NULL,            -- purchase | consume | refund | adjust
    lesson_id   INTEGER,
    package_id  INTEGER,
    comment     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS lessons (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id    INTEGER NOT NULL REFERENCES coaches(id),
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    date        TEXT NOT NULL,            -- YYYY-MM-DD
    start       TEXT NOT NULL,            -- HH:MM
    duration    INTEGER NOT NULL DEFAULT 60,
    kind        TEXT NOT NULL DEFAULT 'package',   -- package | single
    status      TEXT NOT NULL DEFAULT 'planned',   -- planned | done | cancelled
    amount      REAL NOT NULL DEFAULT 0,
    paid        INTEGER NOT NULL DEFAULT 0,
    confirm     TEXT NOT NULL DEFAULT 'none',      -- none | pending | confirmed | declined
    confirm_at  TEXT,
    remind_24   INTEGER NOT NULL DEFAULT 0,
    remind_2    INTEGER NOT NULL DEFAULT 0,
    note        TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS payments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    lesson_id   INTEGER,
    package_id  INTEGER,
    amount      REAL NOT NULL,
    method      TEXT,                     -- cash | card
    paid_at     TEXT NOT NULL,
    note        TEXT
);

CREATE TABLE IF NOT EXISTS rates (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id    INTEGER NOT NULL REFERENCES coaches(id) ON DELETE CASCADE,
    duration    INTEGER NOT NULL,          -- минуты
    price       REAL NOT NULL DEFAULT 0,
    UNIQUE(coach_id, duration)
);

-- Приглашения тренеров: ссылка вида https://t.me/<bot>?start=inv_<token>
CREATE TABLE IF NOT EXISTS invites (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    token        TEXT NOT NULL UNIQUE,
    note         TEXT,
    created_by   INTEGER REFERENCES coaches(id),
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    used_by_tg   INTEGER,
    used_by_name TEXT,
    used_at      TEXT
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Приглашение клиента в бот: ссылка https://t.me/<bot>?start=cli_<token>
CREATE TABLE IF NOT EXISTS client_invites (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    token      TEXT NOT NULL UNIQUE,
    client_id  INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    used_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_lessons_coach_date ON lessons(coach_id, date);
CREATE INDEX IF NOT EXISTS idx_lessons_client_date ON lessons(client_id, date);
CREATE INDEX IF NOT EXISTS idx_ledger_client ON ledger(client_id);
CREATE INDEX IF NOT EXISTS idx_payments_client ON payments(client_id);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def session():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with session() as conn:
        conn.executescript(SCHEMA)
        # Lightweight migration for databases created before reminder flags existed.
        for column in ("remind_24", "remind_2"):
            try:
                conn.execute(f"ALTER TABLE lessons ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError:
                pass
        try:
            conn.execute("ALTER TABLE payments ADD COLUMN method TEXT")
        except sqlite3.OperationalError:
            pass


def balance(conn: sqlite3.Connection, client_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(delta), 0) AS b FROM ledger WHERE client_id = ?",
        (client_id,),
    ).fetchone()
    return int(row["b"])


def debt(conn: sqlite3.Connection, client_id: int) -> float:
    row = conn.execute(
        """SELECT COALESCE(SUM(amount), 0) AS d FROM lessons
           WHERE client_id = ? AND status = 'done' AND paid = 0""",
        (client_id,),
    ).fetchone()
    return float(row["d"])


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
