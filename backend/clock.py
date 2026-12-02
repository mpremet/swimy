"""Единое «сейчас» приложения.

Сервер может стоять в UTC, а тренер — в Москве: тогда «сегодня» и напоминания
разъезжаются на несколько часов. Часовой пояс задаётся переменной APP_TIMEZONE
(по умолчанию Europe/Moscow) и применяется везде, где считается текущая дата.

Возвращаем наивные datetime в поясе приложения — так сравнения с датами
занятий (`date` + `start`, тоже локальные) остаются простыми.
"""
from __future__ import annotations

import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ_NAME = os.environ.get("APP_TIMEZONE", "Europe/Moscow").strip() or "Europe/Moscow"

try:
    TZ: ZoneInfo | None = ZoneInfo(TZ_NAME)
except Exception:  # нет tzdata или опечатка в имени
    TZ = None


def now() -> datetime:
    """Текущее время в поясе приложения, без tzinfo."""
    if TZ is None:
        return datetime.now()
    return datetime.now(TZ).replace(tzinfo=None)


def today() -> date:
    return now().date()


def today_iso() -> str:
    return today().isoformat()


def month_iso() -> str:
    return now().strftime("%Y-%m")
