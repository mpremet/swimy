"""Приглашения тренеров: одноразовая ссылка из админки.

Вынесено из бота, чтобы логику можно было проверить без Telegram.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

OK = "ok"
USED = "used"
NOT_FOUND = "not_found"
ALREADY = "already"


def claim(conn: sqlite3.Connection, token: str, tg_id: int, name: str,
          username: str | None = None) -> str:
    """Пытается превратить приглашение в тренера.

    Возвращает OK, USED, NOT_FOUND или ALREADY. Обновление идёт с условием
    `used_at IS NULL`, поэтому два одновременных перехода по одной ссылке
    не создадут двух тренеров.
    """
    name = (name or "Тренер").strip() or "Тренер"

    busy = conn.execute(
        "SELECT 1 FROM coaches WHERE tg_id = ? UNION SELECT 1 FROM clients WHERE tg_id = ?",
        (tg_id, tg_id),
    ).fetchone()
    if busy:
        return ALREADY

    invite = conn.execute("SELECT * FROM invites WHERE token = ?", (token,)).fetchone()
    if not invite:
        return NOT_FOUND
    if invite["used_at"]:
        return USED

    claimed = conn.execute(
        """UPDATE invites SET used_by_tg = ?, used_by_name = ?, used_at = ?
           WHERE id = ? AND used_at IS NULL""",
        (tg_id, name, datetime.now().isoformat(timespec="seconds"), invite["id"]),
    )
    if claimed.rowcount == 0:
        return USED

    conn.execute(
        "INSERT INTO coaches (tg_id, name, username) VALUES (?, ?, ?)",
        (tg_id, name, username),
    )
    return OK
