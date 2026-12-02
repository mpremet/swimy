"""Приглашение клиента в бот.

Тренер не вводит Telegram ID руками: он показывает клиенту QR, клиент открывает
бота, и его аккаунт привязывается к существующей карточке.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

OK = "ok"
USED = "used"
NOT_FOUND = "not_found"
ALREADY = "already"
BUSY = "busy"


def claim(conn: sqlite3.Connection, token: str, tg_id: int, username: str | None = None) -> str:
    """Привязывает Telegram к клиенту по одноразовому токену."""
    busy = conn.execute(
        "SELECT 1 FROM coaches WHERE tg_id = ? UNION SELECT 1 FROM clients WHERE tg_id = ?",
        (tg_id, tg_id),
    ).fetchone()
    if busy:
        return ALREADY

    invite = conn.execute("SELECT * FROM client_invites WHERE token = ?", (token,)).fetchone()
    if not invite:
        return NOT_FOUND
    if invite["used_at"]:
        return USED

    client = conn.execute(
        "SELECT * FROM clients WHERE id = ?", (invite["client_id"],)
    ).fetchone()
    if not client or client["tg_id"]:
        return BUSY

    claimed = conn.execute(
        "UPDATE client_invites SET used_at = ? WHERE id = ? AND used_at IS NULL",
        (datetime.now().isoformat(timespec="seconds"), invite["id"]),
    )
    if claimed.rowcount == 0:
        return USED

    conn.execute("UPDATE clients SET tg_id = ? WHERE id = ?", (tg_id, client["id"]))
    return OK


def client_by_tg(conn: sqlite3.Connection, tg_id: int):
    return conn.execute("SELECT * FROM clients WHERE tg_id = ?", (tg_id,)).fetchone()
