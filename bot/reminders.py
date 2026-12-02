"""Reminder selection and message texts.

Kept free of aiogram so the logic can be unit-tested without a bot token.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from backend import clock


def lesson_datetime(date_str: str, start: str) -> datetime:
    return datetime.fromisoformat(f"{date_str}T{start}")


def due_lessons(conn: sqlite3.Connection, now: datetime, within_hours: int,
                flag_column: str) -> list[sqlite3.Row]:
    """Lessons starting in (0, within_hours] that were not reminded yet."""
    assert flag_column in ("remind_24", "remind_2")
    horizon = (now + timedelta(hours=within_hours)).date().isoformat()
    rows = conn.execute(
        f"""SELECT l.*, c.name AS client_name, c.tg_id AS client_tg, c.phone AS client_phone,
                   co.name AS coach_name, co.tg_id AS coach_tg, co.username AS coach_username
            FROM lessons l
            JOIN clients c ON c.id = l.client_id
            JOIN coaches co ON co.id = l.coach_id
            WHERE l.status = 'planned'
              AND l.{flag_column} = 0
              AND c.tg_id IS NOT NULL
              AND l.date BETWEEN ? AND ?
            ORDER BY l.date, l.start""",
        (now.date().isoformat(), horizon),
    ).fetchall()

    result = []
    for row in rows:
        delta = (lesson_datetime(row["date"], row["start"]) - now).total_seconds()
        if 0 < delta <= within_hours * 3600:
            result.append(row)
    return result


def mark_reminded(conn: sqlite3.Connection, lesson_id: int, flag_column: str) -> None:
    assert flag_column in ("remind_24", "remind_2")
    conn.execute(f"UPDATE lessons SET {flag_column} = 1 WHERE id = ?", (lesson_id,))


RU_MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
             "августа", "сентября", "октября", "ноября", "декабря"]
RU_WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


def human_when(date_str: str, start: str, now: datetime | None = None) -> str:
    now = now or clock.now()
    dt = lesson_datetime(date_str, start)
    days = (dt.date() - now.date()).days
    if days == 0:
        prefix = "сегодня"
    elif days == 1:
        prefix = "завтра"
    elif days == 2:
        prefix = "послезавтра"
    else:
        prefix = f"{dt.day} {RU_MONTHS[dt.month - 1]}, {RU_WEEKDAYS[dt.weekday()]}"
    return f"{prefix} в {start}"


def reminder_text(row: sqlite3.Row, now: datetime | None = None) -> str:
    when = human_when(row["date"], row["start"], now)
    coach_first = (row["coach_name"] or "").split(" ")[0]
    return (f"🏊 Свими: тренировка {when}\n"
            f"Тренер: {coach_first}\n\n"
            f"Всё в силе?")


def confirm_keyboard_data(lesson_id: int, answer: str) -> str:
    return f"cf:{lesson_id}:{answer}"
