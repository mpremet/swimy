"""Telegram Mini App authentication.

Production: the client sends `Authorization: tma <initData>`; we verify the HMAC
signature with the bot token, exactly as Telegram documents it.

Development: with no bot token configured (or SWIM_DEV=1) the client may send
`X-Debug-Tg: <telegram_id>` so the app can be opened in a normal browser.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from urllib.parse import parse_qsl

from fastapi import Header, HTTPException

from . import db

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
DEV_MODE = os.environ.get("SWIM_DEV", "").strip() in ("1", "true", "yes") or not BOT_TOKEN


def validate_init_data(init_data: str, bot_token: str, max_age: int = 86400) -> dict | None:
    if not init_data:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    except ValueError:
        return None
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        return None
    try:
        auth_date = int(pairs.get("auth_date", "0"))
    except ValueError:
        return None
    if max_age and time.time() - auth_date > max_age:
        return None
    raw_user = pairs.get("user")
    if not raw_user:
        return None
    try:
        return json.loads(raw_user)
    except json.JSONDecodeError:
        return None


def _telegram_user(authorization: str | None, debug_tg: str | None) -> dict:
    if authorization and authorization.lower().startswith("tma "):
        user = validate_init_data(authorization[4:].strip(), BOT_TOKEN)
        if not user:
            raise HTTPException(status_code=401, detail="bad_init_data")
        return user
    if DEV_MODE and debug_tg:
        try:
            return {"id": int(debug_tg), "first_name": "Debug"}
        except ValueError:
            raise HTTPException(status_code=401, detail="bad_debug_header")
    raise HTTPException(status_code=401, detail="no_auth")


def current_identity(
    authorization: str | None = Header(default=None),
    x_debug_tg: str | None = Header(default=None),
) -> dict:
    """Resolve the caller to a coach or a client record."""
    tg_user = _telegram_user(authorization, x_debug_tg)
    tg_id = int(tg_user["id"])
    with db.session() as conn:
        coach = conn.execute("SELECT * FROM coaches WHERE tg_id = ?", (tg_id,)).fetchone()
        if coach:
            return {"role": "coach", "tg_id": tg_id, "coach": dict(coach), "client": None,
                    "tg": tg_user}
        client = conn.execute("SELECT * FROM clients WHERE tg_id = ?", (tg_id,)).fetchone()
        if client:
            return {"role": "client", "tg_id": tg_id, "coach": None, "client": dict(client),
                    "tg": tg_user}
        # Пустая база — подскажем клиенту, что он может стать владельцем через /start.
        coaches_count = conn.execute("SELECT COUNT(*) AS n FROM coaches").fetchone()["n"]
        bot_username = db.get_meta(conn, "bot_username")
    raise HTTPException(status_code=403, detail={
        "code": "not_registered",
        "can_bootstrap": coaches_count == 0,
        "bot_username": bot_username,
    })


def require_coach(identity: dict = None) -> dict:
    if identity["role"] != "coach":
        raise HTTPException(status_code=403, detail="coach_only")
    return identity["coach"]


def require_client(identity: dict = None) -> dict:
    if identity["role"] != "client":
        raise HTTPException(status_code=403, detail="client_only")
    return identity["client"]


def require_owner(identity: dict = None) -> dict:
    """Владелец сервиса — тренер с флагом is_owner."""
    coach = require_coach(identity)
    if not coach["is_owner"]:
        raise HTTPException(status_code=403, detail="admin_only")
    return coach
