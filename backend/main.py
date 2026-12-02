"""HTTP API for the swimming coach Mini App."""
from __future__ import annotations

import base64
import io
import logging
import pathlib
import re
import secrets
import sqlite3
from datetime import date as date_cls
from datetime import datetime
from typing import Literal, Optional

import qrcode
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, clock, db

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="Swim Coach API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# ---------------------------------------------------------------- helpers

def check_date(value: str) -> str:
    if not DATE_RE.match(value):
        raise HTTPException(422, "bad_date")
    try:
        date_cls.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "bad_date")
    return value


def check_time(value: str) -> str:
    if not TIME_RE.match(value):
        raise HTTPException(422, "bad_time")
    return value


def check_duration(value: int) -> int:
    if value < 15 or value > 240 or value % 5:
        raise HTTPException(422, "bad_duration")
    return value


def fmt_end(start: str, duration: int) -> str:
    hours, minutes = (int(part) for part in start.split(":"))
    total = hours * 60 + minutes + duration
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def lesson_dict(row: sqlite3.Row, balance_by_client: dict[int, int] | None = None) -> dict:
    balance = None
    if balance_by_client is not None:
        balance = balance_by_client.get(row["client_id"], 0)
    return {
        "id": row["id"],
        "date": row["date"],
        "start": row["start"],
        "end": fmt_end(row["start"], row["duration"]),
        "duration": row["duration"],
        "kind": row["kind"],
        "status": row["status"],
        "amount": float(row["amount"]),
        "paid": bool(row["paid"]),
        "method": (row["pay_method"] if "pay_method" in row.keys() else None),
        "confirm": row["confirm"],
        "note": row["note"],
        "client": {
            "id": row["client_id"],
            "name": row["client_name"],
            "balance": balance,
        },
    }


def ensure_client(conn: sqlite3.Connection, coach_id: int, client_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM clients WHERE id = ? AND coach_id = ?", (client_id, coach_id)
    ).fetchone()
    if not row:
        raise HTTPException(404, "client_not_found")
    return row


def ensure_lesson(conn: sqlite3.Connection, coach_id: int, lesson_id: int) -> sqlite3.Row:
    row = conn.execute(
        """SELECT l.*, c.name AS client_name FROM lessons l
           JOIN clients c ON c.id = l.client_id
           WHERE l.id = ? AND l.coach_id = ?""",
        (lesson_id, coach_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "lesson_not_found")
    return row


def sync_ledger(conn: sqlite3.Connection, lesson_id: int) -> None:
    """A package lesson that was actually held consumes exactly one unit."""
    row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    conn.execute("DELETE FROM ledger WHERE lesson_id = ? AND kind = 'consume'", (lesson_id,))
    if row and row["status"] == "done" and row["kind"] == "package":
        conn.execute(
            """INSERT INTO ledger (client_id, delta, kind, lesson_id, comment)
               VALUES (?, -1, 'consume', ?, 'тренировка проведена')""",
            (row["client_id"], lesson_id),
        )


def sync_payment(conn: sqlite3.Connection, lesson_id: int, method: str | None = None) -> None:
    """Mirror the 'paid' checkbox of a lesson into the payments journal."""
    row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    existing = conn.execute("SELECT method FROM payments WHERE lesson_id = ?", (lesson_id,)).fetchone()
    if method is None and existing:
        method = existing["method"]
    conn.execute("DELETE FROM payments WHERE lesson_id = ?", (lesson_id,))
    if row and row["paid"] and row["amount"] > 0:
        conn.execute(
            """INSERT INTO payments (client_id, lesson_id, amount, method, paid_at, note)
               VALUES (?, ?, ?, ?, ?, 'оплата занятия')""",
            (row["client_id"], lesson_id, row["amount"], method, row["date"]),
        )


def client_summary(conn: sqlite3.Connection, client_id: int) -> dict:
    return {
        "balance": db.balance(conn, client_id),
        "debt": db.debt(conn, client_id),
    }


# ---------------------------------------------------------------- models

class LessonIn(BaseModel):
    client_id: int
    date: str
    start: str
    duration: int = 60
    kind: Literal["package", "single"] = "package"
    amount: float = 0
    note: Optional[str] = None


class LessonPatch(BaseModel):
    date: Optional[str] = None
    start: Optional[str] = None
    duration: Optional[int] = None
    kind: Optional[Literal["package", "single"]] = None
    status: Optional[Literal["planned", "done", "cancelled"]] = None
    amount: Optional[float] = None
    paid: Optional[bool] = None
    method: Optional[Literal["cash", "card"]] = None
    note: Optional[str] = None
    confirm: Optional[Literal["none", "pending", "confirmed", "declined"]] = None


class PaymentIn(BaseModel):
    client_id: int
    amount: float = Field(gt=0)
    method: Literal["cash", "card"] = "cash"
    paid_at: Optional[str] = None
    note: Optional[str] = None
    lesson_id: Optional[int] = None


class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = None
    tg_id: Optional[int] = None
    note: Optional[str] = None


class ClientPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = None
    note: Optional[str] = None
    tg_id: Optional[int] = None


class PackageIn(BaseModel):
    lessons_total: int = Field(gt=0, le=200)
    price: float = Field(default=0, ge=0)
    purchased_at: Optional[str] = None
    note: Optional[str] = None


class AdjustIn(BaseModel):
    delta: int
    comment: Optional[str] = None


class RateIn(BaseModel):
    duration: int = Field(ge=5, le=600)
    price: float = Field(ge=0)


class RatePatch(BaseModel):
    price: float = Field(ge=0)


class ConfirmIn(BaseModel):
    status: Literal["confirmed", "declined"]


# ---------------------------------------------------------------- public

@router.get("/health")
def health():
    return {"ok": True, "dev_mode": auth.DEV_MODE}


@router.get("/dev/users")
def dev_users():
    if not auth.DEV_MODE:
        raise HTTPException(404, "not_found")
    with db.session() as conn:
        coaches = conn.execute("SELECT id, tg_id, name FROM coaches ORDER BY id").fetchall()
        clients = conn.execute("SELECT id, tg_id, name, coach_id FROM clients ORDER BY id").fetchall()
    return {
        "coaches": [dict(row) for row in coaches],
        "clients": [dict(row) for row in clients],
    }


@router.get("/me")
def me(identity: dict = Depends(auth.current_identity)):
    if identity["role"] == "coach":
        coach = identity["coach"]
        with db.session() as conn:
            clients_count = conn.execute(
                "SELECT COUNT(*) AS n FROM clients WHERE coach_id = ?", (coach["id"],)
            ).fetchone()["n"]
        return {"role": "coach", "coach": coach, "clients_count": clients_count,
                "dev_mode": auth.DEV_MODE}
    client = identity["client"]
    with db.session() as conn:
        coach = conn.execute("SELECT * FROM coaches WHERE id = ?", (client["coach_id"],)).fetchone()
        summary = client_summary(conn, client["id"])
    return {"role": "client", "client": {**client, **summary},
            "coach": {"id": coach["id"], "name": coach["name"], "username": coach["username"],
                      "phone": coach["phone"]},
            "dev_mode": auth.DEV_MODE}


# ---------------------------------------------------------------- coach

@router.get("/coach/day")
def coach_day(date: str = Query(default_factory=lambda: clock.today_iso()),
              identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    check_date(date)
    with db.session() as conn:
        rows = conn.execute(
            """SELECT l.*, c.name AS client_name,
                      (SELECT p.method FROM payments p WHERE p.lesson_id = l.id
                        ORDER BY p.id DESC LIMIT 1) AS pay_method
               FROM lessons l
               JOIN clients c ON c.id = l.client_id
               WHERE l.coach_id = ? AND l.date = ?
               ORDER BY l.start, l.id""",
            (coach["id"], date),
        ).fetchall()

        balances: dict[int, int] = {}
        if rows:
            ids = sorted({row["client_id"] for row in rows})
            placeholders = ",".join("?" * len(ids))
            for stat in conn.execute(
                f"SELECT client_id, COALESCE(SUM(delta), 0) AS b FROM ledger "
                f"WHERE client_id IN ({placeholders}) GROUP BY client_id",
                ids,
            ):
                balances[stat["client_id"]] = int(stat["b"])

        lessons = [lesson_dict(row, balances) for row in rows]
        active = [item for item in lessons if item["status"] != "cancelled"]
        collected = conn.execute(
            """SELECT COALESCE(SUM(p.amount), 0) AS s FROM payments p
               JOIN clients c ON c.id = p.client_id
               WHERE c.coach_id = ? AND substr(p.paid_at, 1, 10) = ?""",
            (coach["id"], date),
        ).fetchone()["s"]

    return {
        "date": date,
        "lessons": lessons,
        "totals": {
            "count": len(active),
            "minutes": sum(item["duration"] for item in active),
            "hours": round(sum(item["duration"] for item in active) / 60, 1),
            "span_from": active[0]["start"] if active else None,
            "span_to": max((item["end"] for item in active), default=None),
            "to_collect": round(sum(i["amount"] for i in lessons if i["status"] == "done" and not i["paid"]), 2),
            "collected": round(float(collected), 2),
            "planned_sum": round(sum(i["amount"] for i in lessons if i["status"] == "planned"), 2),
        },
    }


@router.get("/coach/clients")
def coach_clients(identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    today = clock.today_iso()
    with db.session() as conn:
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COALESCE(SUM(delta), 0) FROM ledger WHERE client_id = c.id) AS balance,
                      (SELECT COALESCE(SUM(amount), 0) FROM lessons
                        WHERE client_id = c.id AND status = 'done' AND paid = 0) AS debt,
                      (SELECT MIN(date || ' ' || start) FROM lessons
                        WHERE client_id = c.id AND date >= ? AND status = 'planned') AS next_at
               FROM clients c WHERE c.coach_id = ? ORDER BY c.name""",
            (today, coach["id"]),
        ).fetchall()

    result = []
    for row in rows:
        item = dict(row)
        item["balance"] = int(item["balance"] or 0)
        item["debt"] = round(float(item["debt"] or 0), 2)
        item["next_at"] = item["next_at"]
        result.append(item)
    return {"clients": result}


@router.post("/coach/clients", status_code=201)
def create_client(payload: ClientIn, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        if payload.tg_id:
            exists = conn.execute(
                "SELECT 1 FROM clients WHERE tg_id = ?", (payload.tg_id,)
            ).fetchone()
            if exists:
                raise HTTPException(409, "tg_id_taken")
        cur = conn.execute(
            "INSERT INTO clients (coach_id, name, phone, note, tg_id) VALUES (?, ?, ?, ?, ?)",
            (coach["id"], payload.name.strip(), payload.phone, payload.note, payload.tg_id),
        )
        client_id = cur.lastrowid
    return {"id": client_id}


@router.get("/coach/clients/{client_id}")
def coach_client(client_id: int, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        client = ensure_client(conn, coach["id"], client_id)
        packages = conn.execute(
            "SELECT * FROM packages WHERE client_id = ? ORDER BY purchased_at DESC, id DESC",
            (client_id,),
        ).fetchall()
        lessons = conn.execute(
            """SELECT l.*, c.name AS client_name FROM lessons l
               JOIN clients c ON c.id = l.client_id
               WHERE l.client_id = ? ORDER BY l.date DESC, l.start DESC LIMIT 60""",
            (client_id,),
        ).fetchall()
        payments = conn.execute(
            "SELECT * FROM payments WHERE client_id = ? ORDER BY paid_at DESC, id DESC LIMIT 60",
            (client_id,),
        ).fetchall()
        summary = client_summary(conn, client_id)
        done = conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS s FROM lessons "
            "WHERE client_id = ? AND status = 'done'", (client_id,)
        ).fetchone()
        purchased = conn.execute(
            "SELECT COALESCE(SUM(lessons_total), 0) AS p FROM packages WHERE client_id = ?",
            (client_id,),
        ).fetchone()["p"]

    return {
        "client": {**dict(client), **summary},
        "purchased": int(purchased),
        "packages": [dict(row) for row in packages],
        "lessons": [lesson_dict(row) for row in lessons],
        "payments": [dict(row) for row in payments],
        "totals": {"done": done["n"], "paid_sum": round(float(done["s"]), 2)},
    }


@router.patch("/coach/clients/{client_id}")
def update_client(client_id: int, payload: ClientPatch,
                  identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    fields, values = [], []
    for key in ("name", "phone", "note", "tg_id"):
        value = getattr(payload, key)
        if value is not None:
            fields.append(f"{key} = ?")
            values.append(value.strip() if key == "name" else value)
    if not fields:
        return {"ok": True}
    with db.session() as conn:
        ensure_client(conn, coach["id"], client_id)
        conn.execute(f"UPDATE clients SET {', '.join(fields)} WHERE id = ?", (*values, client_id))
    return {"ok": True}


@router.post("/coach/clients/{client_id}/invite", status_code=201)
def invite_client(client_id: int, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        client = ensure_client(conn, coach["id"], client_id)
        if client["tg_id"]:
            raise HTTPException(409, "client_linked")
        token = secrets.token_urlsafe(9)
        conn.execute(
            "INSERT INTO client_invites (token, client_id) VALUES (?, ?)",
            (token, client_id),
        )
        link = invite_url(conn, f"cli_{token}")
    return {
        "token": token,
        "link": link,
        "qr": qr_data_uri(link) if link else None,
    }


@router.post("/coach/clients/{client_id}/packages", status_code=201)
def add_package(client_id: int, payload: PackageIn,
                identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    purchased_at = check_date(payload.purchased_at or clock.today_iso())
    with db.session() as conn:
        ensure_client(conn, coach["id"], client_id)
        cur = conn.execute(
            "INSERT INTO packages (client_id, lessons_total, price, purchased_at, note) VALUES (?, ?, ?, ?, ?)",
            (client_id, payload.lessons_total, payload.price, purchased_at, payload.note),
        )
        package_id = cur.lastrowid
        conn.execute(
            """INSERT INTO ledger (client_id, delta, kind, package_id, comment)
               VALUES (?, ?, 'purchase', ?, ?)""",
            (client_id, payload.lessons_total, package_id,
             f"абонемент {payload.lessons_total} занятий"),
        )
        if payload.price > 0:
            conn.execute(
                """INSERT INTO payments (client_id, package_id, amount, paid_at, note)
                   VALUES (?, ?, ?, ?, 'оплата абонемента')""",
                (client_id, package_id, payload.price, purchased_at),
            )
        balance = db.balance(conn, client_id)
    return {"id": package_id, "balance": balance}


@router.post("/coach/clients/{client_id}/adjust")
def adjust_balance(client_id: int, payload: AdjustIn,
                   identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    if payload.delta == 0:
        raise HTTPException(422, "zero_delta")
    with db.session() as conn:
        ensure_client(conn, coach["id"], client_id)
        conn.execute(
            """INSERT INTO ledger (client_id, delta, kind, comment) VALUES (?, ?, 'adjust', ?)""",
            (client_id, payload.delta, payload.comment or "ручная корректировка"),
        )
        balance = db.balance(conn, client_id)
    return {"balance": balance}


@router.post("/coach/lessons", status_code=201)
def create_lesson(payload: LessonIn, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    check_date(payload.date)
    check_time(payload.start)
    check_duration(payload.duration)
    with db.session() as conn:
        ensure_client(conn, coach["id"], payload.client_id)
        cur = conn.execute(
            """INSERT INTO lessons (coach_id, client_id, date, start, duration, kind, amount, note)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (coach["id"], payload.client_id, payload.date, payload.start, payload.duration,
             payload.kind, payload.amount, payload.note),
        )
        lesson_id = cur.lastrowid
        sync_ledger(conn, lesson_id)
    return {"id": lesson_id, "end": fmt_end(payload.start, payload.duration)}


@router.patch("/coach/lessons/{lesson_id}")
def patch_lesson(lesson_id: int, payload: LessonPatch,
                 identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    fields, values = [], []
    if payload.date is not None:
        fields.append("date = ?"), values.append(check_date(payload.date))
    if payload.start is not None:
        fields.append("start = ?"), values.append(check_time(payload.start))
    if payload.duration is not None:
        fields.append("duration = ?"), values.append(check_duration(payload.duration))
    if payload.kind is not None:
        fields.append("kind = ?"), values.append(payload.kind)
    if payload.status is not None:
        fields.append("status = ?"), values.append(payload.status)
    if payload.amount is not None:
        if payload.amount < 0:
            raise HTTPException(422, "bad_amount")
        fields.append("amount = ?"), values.append(payload.amount)
    if payload.paid is not None:
        fields.append("paid = ?"), values.append(1 if payload.paid else 0)
    if payload.note is not None:
        fields.append("note = ?"), values.append(payload.note)
    if payload.confirm is not None:
        fields.append("confirm = ?"), values.append(payload.confirm)
        fields.append("confirm_at = ?"), values.append(clock.now().isoformat(timespec="seconds"))

    with db.session() as conn:
        ensure_lesson(conn, coach["id"], lesson_id)
        if fields:
            conn.execute(
                f"UPDATE lessons SET {', '.join(fields)} WHERE id = ?", (*values, lesson_id)
            )
        sync_ledger(conn, lesson_id)
        sync_payment(conn, lesson_id, payload.method)
        row = ensure_lesson(conn, coach["id"], lesson_id)
        balance = db.balance(conn, row["client_id"])
    return lesson_dict(row, {row["client_id"]: balance})


@router.delete("/coach/lessons/{lesson_id}")
def delete_lesson(lesson_id: int, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        ensure_lesson(conn, coach["id"], lesson_id)
        conn.execute("DELETE FROM ledger WHERE lesson_id = ?", (lesson_id,))
        conn.execute("DELETE FROM payments WHERE lesson_id = ?", (lesson_id,))
        conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
    return {"ok": True}


@router.post("/coach/payments", status_code=201)
def add_payment(payload: PaymentIn, identity: dict = Depends(auth.current_identity)):
    """Оплата наличными или переводом. Без привязки к занятию закрывает долг
    со старейших занятий, остаток остаётся авансом."""
    coach = auth.require_coach(identity)
    paid_at = check_date(payload.paid_at or clock.today_iso())
    amount = round(float(payload.amount), 2)
    if amount <= 0:
        raise HTTPException(422, "bad_amount")
    credit = 0.0

    with db.session() as conn:
        client = ensure_client(conn, coach["id"], payload.client_id)
        if payload.lesson_id:
            lesson = ensure_lesson(conn, coach["id"], payload.lesson_id)
            if lesson["client_id"] != client["id"]:
                raise HTTPException(422, "lesson_client_mismatch")
            conn.execute("UPDATE lessons SET paid = 1 WHERE id = ?", (payload.lesson_id,))
            conn.execute(
                """INSERT INTO payments (client_id, lesson_id, amount, method, paid_at, note)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (client["id"], payload.lesson_id, amount, payload.method, paid_at,
                 payload.note or "оплата занятия"),
            )
            return {"ok": True, "credit": 0}

        remaining = amount
        unpaid = conn.execute(
            """SELECT * FROM lessons WHERE client_id = ? AND status = 'done' AND paid = 0
               ORDER BY date, start, id""",
            (client["id"],),
        ).fetchall()
        for lesson in unpaid:
            price = float(lesson["amount"])
            if price <= 0 or price > remaining:
                continue
            conn.execute("UPDATE lessons SET paid = 1 WHERE id = ?", (lesson["id"],))
            conn.execute(
                """INSERT INTO payments (client_id, lesson_id, amount, method, paid_at, note)
                   VALUES (?, ?, ?, ?, ?, 'оплата занятия')""",
                (client["id"], lesson["id"], price, payload.method, paid_at),
            )
            remaining = round(remaining - price, 2)

        if remaining > 0:
            credit = remaining
            conn.execute(
                """INSERT INTO payments (client_id, amount, method, paid_at, note)
                   VALUES (?, ?, ?, ?, ?)""",
                (client["id"], remaining, payload.method, paid_at, payload.note or "аванс"),
            )

    return {"ok": True, "credit": credit}


@router.get("/coach/payments")
def coach_payments(month: Optional[str] = None, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    month = month or clock.month_iso()
    if not re.match(r"^\d{4}-\d{2}$", month):
        raise HTTPException(422, "bad_month")
    with db.session() as conn:
        rows = conn.execute(
            """SELECT p.*, c.name AS client_name FROM payments p
               JOIN clients c ON c.id = p.client_id
               WHERE c.coach_id = ? AND substr(p.paid_at, 1, 7) = ?
               ORDER BY p.paid_at DESC, p.id DESC""",
            (coach["id"], month),
        ).fetchall()
    total = round(sum(float(row["amount"]) for row in rows), 2)
    return {"month": month, "total": total, "payments": [dict(row) for row in rows]}


# ---------------------------------------------------------------- rates

def check_rate_duration(value: int) -> int:
    if value < 5 or value > 600 or value % 5:
        raise HTTPException(422, "bad_duration")
    return value


@router.get("/coach/rates")
def coach_rates(identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        rows = conn.execute(
            "SELECT id, duration, price FROM rates WHERE coach_id = ? ORDER BY duration",
            (coach["id"],),
        ).fetchall()
    return {"rates": [dict(row) for row in rows]}


@router.post("/coach/rates", status_code=201)
def add_rate(payload: RateIn, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    duration = check_rate_duration(payload.duration)
    with db.session() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO rates (coach_id, duration, price) VALUES (?, ?, ?)",
                (coach["id"], duration, payload.price),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "rate_exists")
        rate_id = cur.lastrowid
    return {"id": rate_id, "duration": duration, "price": payload.price}


@router.patch("/coach/rates/{rate_id}")
def update_rate(rate_id: int, payload: RatePatch,
                identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        row = conn.execute(
            "SELECT * FROM rates WHERE id = ? AND coach_id = ?", (rate_id, coach["id"])
        ).fetchone()
        if not row:
            raise HTTPException(404, "rate_not_found")
        conn.execute("UPDATE rates SET price = ? WHERE id = ?", (payload.price, rate_id))
    return {"id": rate_id, "duration": row["duration"], "price": payload.price}


@router.delete("/coach/rates/{rate_id}")
def delete_rate(rate_id: int, identity: dict = Depends(auth.current_identity)):
    coach = auth.require_coach(identity)
    with db.session() as conn:
        row = conn.execute(
            "SELECT id FROM rates WHERE id = ? AND coach_id = ?", (rate_id, coach["id"])
        ).fetchone()
        if not row:
            raise HTTPException(404, "rate_not_found")
        conn.execute("DELETE FROM rates WHERE id = ?", (rate_id,))
    return {"ok": True}


# ---------------------------------------------------------------- admin (владелец сервиса)

class InviteIn(BaseModel):
    note: Optional[str] = None


def qr_data_uri(text: str) -> str:
    image = qrcode.make(text)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def invite_link(conn: sqlite3.Connection, token: str) -> Optional[str]:
    return invite_url(conn, f"inv_{token}")


def invite_url(conn: sqlite3.Connection, payload: str) -> Optional[str]:
    username = db.get_meta(conn, "bot_username")
    if not username:
        return None
    return f"https://t.me/{username}?start={payload}"


@router.get("/admin/overview")
def admin_overview(month: Optional[str] = None, identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    month = month or clock.month_iso()
    if not re.match(r"^\d{4}-\d{2}$", month):
        raise HTTPException(422, "bad_month")
    with db.session() as conn:
        coaches = conn.execute("SELECT COUNT(*) AS n FROM coaches").fetchone()["n"]
        clients = conn.execute("SELECT COUNT(*) AS n FROM clients").fetchone()["n"]
        lessons = conn.execute(
            "SELECT COUNT(*) AS n FROM lessons WHERE status = 'done' AND substr(date, 1, 7) = ?",
            (month,),
        ).fetchone()["n"]
        revenue = conn.execute(
            """SELECT COALESCE(SUM(p.amount), 0) AS s FROM payments p
               JOIN clients c ON c.id = p.client_id
               WHERE substr(p.paid_at, 1, 7) = ?""",
            (month,),
        ).fetchone()["s"]
        active = conn.execute(
            """SELECT COUNT(DISTINCT coach_id) AS n FROM lessons
               WHERE status = 'done' AND substr(date, 1, 7) = ?""",
            (month,),
        ).fetchone()["n"]
        pending = conn.execute(
            "SELECT COUNT(*) AS n FROM invites WHERE used_at IS NULL"
        ).fetchone()["n"]
        bot_username = db.get_meta(conn, "bot_username")
    return {
        "month": month,
        "coaches": coaches,
        "clients": clients,
        "lessons_month": lessons,
        "revenue_month": round(float(revenue), 2),
        "active_coaches": active,
        "pending_invites": pending,
        "bot_username": bot_username,
    }


@router.get("/admin/coaches")
def admin_coaches(month: Optional[str] = None, identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    month = month or clock.month_iso()
    if not re.match(r"^\d{4}-\d{2}$", month):
        raise HTTPException(422, "bad_month")
    with db.session() as conn:
        rows = conn.execute(
            """SELECT co.id, co.name, co.username, co.phone, co.tg_id, co.is_owner,
                      (SELECT COUNT(*) FROM clients c WHERE c.coach_id = co.id) AS clients,
                      (SELECT COUNT(*) FROM lessons l
                        WHERE l.coach_id = co.id AND l.status = 'done'
                          AND substr(l.date, 1, 7) = ?) AS lessons_month,
                      (SELECT COALESCE(SUM(p.amount), 0) FROM payments p
                        JOIN clients c2 ON c2.id = p.client_id
                        WHERE c2.coach_id = co.id
                          AND substr(p.paid_at, 1, 7) = ?) AS revenue_month,
                      (SELECT MAX(l2.date) FROM lessons l2 WHERE l2.coach_id = co.id) AS last_lesson
               FROM coaches co ORDER BY co.name""",
            (month, month),
        ).fetchall()
    coaches = []
    for row in rows:
        item = dict(row)
        item["revenue_month"] = round(float(item["revenue_month"] or 0), 2)
        coaches.append(item)
    return {"month": month, "coaches": coaches}


@router.get("/admin/clients")
def admin_clients(identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    with db.session() as conn:
        rows = conn.execute(
            """SELECT cl.id, cl.name, cl.phone, cl.tg_id, cl.note,
                      co.id AS coach_id, co.name AS coach_name,
                      (SELECT COALESCE(SUM(delta), 0) FROM ledger WHERE client_id = cl.id) AS balance,
                      (SELECT COALESCE(SUM(amount), 0) FROM lessons
                        WHERE client_id = cl.id AND status = 'done' AND paid = 0) AS debt,
                      (SELECT MAX(date) FROM lessons WHERE client_id = cl.id) AS last_lesson
               FROM clients cl JOIN coaches co ON co.id = cl.coach_id
               ORDER BY co.name, cl.name""",
        ).fetchall()
    clients = []
    for row in rows:
        item = dict(row)
        item["balance"] = int(item["balance"] or 0)
        item["debt"] = round(float(item["debt"] or 0), 2)
        clients.append(item)
    return {"clients": clients}


@router.get("/admin/invites")
def admin_invites(identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    with db.session() as conn:
        rows = conn.execute("SELECT * FROM invites ORDER BY id DESC").fetchall()
        invites = []
        for row in rows:
            item = dict(row)
            item["link"] = invite_link(conn, row["token"])
            invites.append(item)
    return {"invites": invites}


@router.post("/admin/invites", status_code=201)
def create_invite(payload: InviteIn, identity: dict = Depends(auth.current_identity)):
    admin = auth.require_owner(identity)
    token = secrets.token_urlsafe(9)
    with db.session() as conn:
        cur = conn.execute(
            "INSERT INTO invites (token, note, created_by) VALUES (?, ?, ?)",
            (token, payload.note, admin["id"]),
        )
        invite_id = cur.lastrowid
        link = invite_link(conn, token)
    return {
        "id": invite_id,
        "token": token,
        "link": link,
        "qr": qr_data_uri(link) if link else None,
    }


@router.get("/admin/invites/{invite_id}/qr")
def invite_qr(invite_id: int, identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    with db.session() as conn:
        row = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
        if not row:
            raise HTTPException(404, "invite_not_found")
        link = invite_link(conn, row["token"])
    if not link:
        raise HTTPException(409, "bot_username_unknown")
    return {"link": link, "qr": qr_data_uri(link)}


@router.delete("/admin/invites/{invite_id}")
def delete_invite(invite_id: int, identity: dict = Depends(auth.current_identity)):
    auth.require_owner(identity)
    with db.session() as conn:
        row = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
        if not row:
            raise HTTPException(404, "invite_not_found")
        if row["used_at"]:
            raise HTTPException(409, "invite_used")
        conn.execute("DELETE FROM invites WHERE id = ?", (invite_id,))
    return {"ok": True}


# ---------------------------------------------------------------- client

@router.get("/client/me")
def client_me(identity: dict = Depends(auth.current_identity)):
    client = auth.require_client(identity)
    today = clock.today_iso()
    with db.session() as conn:
        coach = conn.execute("SELECT * FROM coaches WHERE id = ?", (client["coach_id"],)).fetchone()
        summary = client_summary(conn, client["id"])
        lessons = conn.execute(
            """SELECT l.*, c.name AS client_name FROM lessons l
               JOIN clients c ON c.id = l.client_id
               WHERE l.client_id = ? ORDER BY l.date DESC, l.start DESC LIMIT 60""",
            (client["id"],),
        ).fetchall()
        next_row = conn.execute(
            """SELECT l.*, c.name AS client_name FROM lessons l
               JOIN clients c ON c.id = l.client_id
               WHERE l.client_id = ? AND l.date >= ? AND l.status = 'planned'
               ORDER BY l.date, l.start LIMIT 1""",
            (client["id"], today),
        ).fetchone()
        purchased = conn.execute(
            "SELECT COALESCE(SUM(lessons_total), 0) AS p FROM packages WHERE client_id = ?",
            (client["id"],),
        ).fetchone()["p"]

    return {
        "client": {**dict(client), **summary},
        "purchased": int(purchased),
        "coach": {"id": coach["id"], "name": coach["name"], "username": coach["username"],
                  "phone": coach["phone"]},
        "next_lesson": lesson_dict(next_row) if next_row else None,
        "lessons": [lesson_dict(row) for row in lessons],
    }


@router.post("/client/lessons/{lesson_id}/confirm")
def client_confirm(lesson_id: int, payload: ConfirmIn,
                   identity: dict = Depends(auth.current_identity)):
    client = auth.require_client(identity)
    with db.session() as conn:
        row = conn.execute(
            "SELECT * FROM lessons WHERE id = ? AND client_id = ?", (lesson_id, client["id"])
        ).fetchone()
        if not row:
            raise HTTPException(404, "lesson_not_found")
        conn.execute(
            "UPDATE lessons SET confirm = ?, confirm_at = ? WHERE id = ?",
            (payload.status, clock.now().isoformat(timespec="seconds"), lesson_id),
        )
    return {"ok": True, "status": payload.status}


# ---------------------------------------------------------------- wiring

app.include_router(router, prefix="/api")

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")


@app.on_event("startup")
def _startup() -> None:
    db.init_db()
    if auth.DEV_MODE:
        logging.getLogger("uvicorn.error").warning(
            "DEMO MODE: вход по заголовку X-Debug-Tg разрешён. "
            "Для продакшена задайте TELEGRAM_BOT_TOKEN и уберите SWIM_DEV."
        )
