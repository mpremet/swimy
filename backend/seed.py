"""Demo data for local development.

Run:  python -m backend.seed           # seed only if the database is empty
      python -m backend.seed --reset   # wipe and seed again
"""
from __future__ import annotations

import sys
from datetime import date, timedelta

from . import clock, db

TODAY = clock.today()


def d(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def add_coach(conn, tg_id: int, name: str, username: str, phone: str, owner: int = 0) -> int:
    cur = conn.execute(
        "INSERT INTO coaches (tg_id, name, username, phone, is_owner) VALUES (?, ?, ?, ?, ?)",
        (tg_id, name, username, phone, owner),
    )
    return cur.lastrowid


def add_client(conn, coach_id: int, tg_id: int | None, name: str, phone: str, note: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO clients (coach_id, tg_id, name, phone, note) VALUES (?, ?, ?, ?, ?)",
        (coach_id, tg_id, name, phone, note),
    )
    return cur.lastrowid


def add_package(conn, client_id: int, total: int, price: float, when: str) -> None:
    cur = conn.execute(
        "INSERT INTO packages (client_id, lessons_total, price, purchased_at) VALUES (?, ?, ?, ?)",
        (client_id, total, price, when),
    )
    conn.execute(
        """INSERT INTO ledger (client_id, delta, kind, package_id, comment, created_at)
           VALUES (?, ?, 'purchase', ?, ?, ?)""",
        (client_id, total, cur.lastrowid, f"абонемент {total} занятий", when),
    )
    if price > 0:
        conn.execute(
            """INSERT INTO payments (client_id, package_id, amount, method, paid_at, note)
               VALUES (?, ?, ?, 'card', ?, 'оплата абонемента')""",
            (client_id, cur.lastrowid, price, when),
        )


def add_lesson(conn, coach_id: int, client_id: int, date_str: str, start: str, duration: int,
               kind: str = "package", status: str = "planned", amount: float = 0,
               paid: int = 0, confirm: str = "none", note: str = "") -> int:
    cur = conn.execute(
        """INSERT INTO lessons (coach_id, client_id, date, start, duration, kind, status,
                                amount, paid, confirm, note)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (coach_id, client_id, date_str, start, duration, kind, status, amount, paid, confirm, note),
    )
    lesson_id = cur.lastrowid
    if status == "done" and kind == "package":
        conn.execute(
            """INSERT INTO ledger (client_id, delta, kind, lesson_id, comment)
               VALUES (?, -1, 'consume', ?, 'тренировка проведена')""",
            (client_id, lesson_id),
        )
    if paid and amount > 0:
        conn.execute(
            """INSERT INTO payments (client_id, lesson_id, amount, method, paid_at, note)
               VALUES (?, ?, ?, 'cash', ?, 'оплата занятия')""",
            (client_id, lesson_id, amount, date_str),
        )
    return lesson_id


def seed() -> None:
    db.init_db()
    with db.session() as conn:
        existing = conn.execute("SELECT COUNT(*) AS n FROM coaches").fetchone()["n"]
        if existing:
            print("Database is not empty, nothing to do. Use --reset to reseed.")
            return

        anna = add_coach(conn, 1001, "Анна Смирнова", "anna_swim", "+7 999 111-22-33", 1)
        dmitry = add_coach(conn, 1002, "Дмитрий Крылов", "dmitry_swim", "+7 999 444-55-66")

        for coach_id, rates in (
            (anna, ((30, 1000), (45, 1500), (60, 2000), (90, 2800))),
            (dmitry, ((30, 1200), (45, 1800), (60, 2400))),
        ):
            for duration, price in rates:
                conn.execute(
                    "INSERT INTO rates (coach_id, duration, price) VALUES (?, ?, ?)",
                    (coach_id, duration, price),
                )

        db.set_meta(conn, "bot_username", "swim_coach_bot")
        conn.execute(
            "INSERT INTO invites (token, note, created_by, created_at) VALUES (?, ?, ?, ?)",
            ("demo-invite-1", "Новый тренер", anna, d(-2)),
        )
        conn.execute(
            """INSERT INTO invites (token, note, created_by, created_at,
                                    used_by_tg, used_by_name, used_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("demo-invite-0", "Дмитрий Крылов", anna, d(-21), 1002, "Дмитрий Крылов", d(-20)),
        )

        ivan = add_client(conn, anna, 2001, "Иван Петров", "+7 916 100-10-10", "Кроль, работает над дыханием")
        maria = add_client(conn, anna, 2002, "Мария Соколова", "+7 916 200-20-20", "Подготовка к заплыву на 1 км")
        olga = add_client(conn, anna, 2003, "Ольга Ким", "+7 916 300-30-30", "Брасс, начинающая")
        egor = add_client(conn, anna, None, "Егор Волков", "+7 916 400-40-40", "Разовые занятия")

        artem = add_client(conn, dmitry, 2005, "Артём Лебедев", "+7 917 500-50-50", "Техника баттерфляя")
        nika = add_client(conn, dmitry, 2006, "Ника Орлова", "+7 917 600-60-60", "Разовые занятия")

        add_package(conn, ivan, 12, 24000, d(-30))
        add_package(conn, maria, 8, 16000, d(-14))
        add_package(conn, olga, 4, 8000, d(-7))
        add_package(conn, artem, 10, 20000, d(-45))

        # Прошедшие занятия
        add_lesson(conn, anna, ivan, d(-8), "13:30", 60, status="done", amount=2000, paid=1)
        add_lesson(conn, anna, ivan, d(-5), "13:30", 45, status="done", amount=1500, paid=1)
        add_lesson(conn, anna, ivan, d(-1), "13:30", 60, status="done", amount=2000, paid=0,
                   confirm="confirmed", note="Оплатит в следующий раз")
        add_lesson(conn, anna, maria, d(-4), "15:00", 45, status="done", amount=1500, paid=1)
        add_lesson(conn, anna, maria, d(-2), "15:00", 45, status="done", amount=1500, paid=1)
        add_lesson(conn, anna, egor, d(-1), "18:30", 60, kind="single", status="done",
                   amount=2500, paid=0, note="Разовое занятие")

        # Сегодня
        add_lesson(conn, anna, ivan, d(0), "13:30", 60, status="done", amount=2000, paid=1,
                   confirm="confirmed")
        add_lesson(conn, anna, maria, d(0), "15:00", 45, status="planned", amount=1500,
                   confirm="confirmed")
        add_lesson(conn, anna, olga, d(0), "17:00", 30, status="planned", amount=1000)
        add_lesson(conn, anna, egor, d(0), "18:30", 60, kind="single", status="planned",
                   amount=2500, note="Разовое занятие")

        # Завтра и послезавтра
        add_lesson(conn, anna, ivan, d(1), "13:30", 60, status="planned", amount=2000,
                   confirm="pending")
        add_lesson(conn, anna, maria, d(1), "15:00", 45, status="planned", amount=1500)
        add_lesson(conn, anna, olga, d(2), "17:00", 30, status="planned", amount=1000)
        add_lesson(conn, anna, ivan, d(3), "13:30", 30, status="planned", amount=1000)
        add_lesson(conn, anna, maria, d(4), "15:00", 45, status="planned", amount=1500)

        # Тренер Дмитрий
        add_lesson(conn, dmitry, artem, d(-3), "10:00", 60, status="done", amount=2000, paid=1)
        add_lesson(conn, dmitry, artem, d(0), "10:00", 60, status="done", amount=2000, paid=1,
                   confirm="confirmed")
        add_lesson(conn, dmitry, nika, d(0), "12:00", 45, kind="single", status="planned",
                   amount=2200)
        add_lesson(conn, dmitry, artem, d(2), "10:00", 60, status="planned", amount=2000)

    print(f"Seeded demo data. Coaches: 2, clients: 6. Today: {TODAY}")


def reset() -> None:
    if db.DB_PATH.exists():
        for suffix in ("", "-wal", "-shm"):
            candidate = db.DB_PATH.with_name(db.DB_PATH.name + suffix)
            if candidate.exists():
                candidate.unlink()
    print("Database wiped.")


if __name__ == "__main__":
    if "--reset" in sys.argv:
        reset()
    seed()
