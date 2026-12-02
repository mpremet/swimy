"""Проверка развёрнутого сервиса.

    python scripts/smoke.py https://swim.example.com

Смотрит, что API живо, страница отдаётся, демо-вход выключен и данные
не отдаются без подписи Telegram. Код возврата 1, если что-то не так.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
ALLOW_DEV = "--dev-ok" in sys.argv
FAILS: list[str] = []


def check(name: str, cond: bool, extra: object = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        FAILS.append(name)


def get(path: str, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    request = urllib.request.Request(BASE + path, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


status, body = get("/api/health")
try:
    health = json.loads(body)
except Exception:
    health = {}
check("health отвечает", status == 200 and health.get("ok") is True, body[:100])
if ALLOW_DEV:
    print(f"INFO демо-режим: {health.get('dev_mode')}")
else:
    check("демо-режим выключен", health.get("dev_mode") is False, health)

status, page = get("/")
check("страница отдаётся", status == 200 and b"<!doctype html" in page.lower(), status)

status, css = get("/styles.css")
check("стили отдаются", status == 200 and b"tabbar" in css, status)

status, _ = get("/api/me")
check("без Telegram вход закрыт", status == 401, status)

if health.get("dev_mode") is False:
    status, _ = get("/api/coach/day", {"X-Debug-Tg": "1"})
    check("демо-заголовок не пускает", status == 401, status)

print()
print("Итог:", "всё хорошо" if not FAILS else f"провалов {len(FAILS)}: {FAILS}")
sys.exit(1 if FAILS else 0)
