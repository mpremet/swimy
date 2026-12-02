"""Tests for reminder selection logic (no bot token needed)."""
import pathlib
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402

FAILS = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        FAILS.append(name)


tmp = pathlib.Path(tempfile.mkdtemp()) / "test.db"
db.DB_PATH = tmp
db.init_db()

now = datetime.now().replace(second=0, microsecond=0)
with db.session() as conn:
    conn.execute("INSERT INTO coaches (tg_id, name) VALUES (900, 'Анна Тест')")
    conn.execute("INSERT INTO clients (coach_id, tg_id, name) VALUES (1, 901, 'Пётр Тест')")
    conn.execute("INSERT INTO clients (coach_id, name) VALUES (1, 'Без Телеграма')")

    def add_lesson(hours_ahead: int, client_id: int = 1) -> int:
        dt = now + timedelta(hours=hours_ahead)
        cur = conn.execute(
            """INSERT INTO lessons (coach_id, client_id, date, start, duration, amount)
               VALUES (1, ?, ?, ?, 60, 2000)""",
            (client_id, dt.date().isoformat(), dt.strftime("%H:%M")),
        )
        return cur.lastrowid

    in_3h = add_lesson(3)
    in_1h = add_lesson(1)
    in_30h = add_lesson(30)
    no_telegram = add_lesson(2, client_id=2)

from bot import reminders  # noqa: E402  (import after DB is configured)

with db.session() as conn:
    due_24 = {row["id"] for row in reminders.due_lessons(conn, now, 24, "remind_24")}
    due_2 = {row["id"] for row in reminders.due_lessons(conn, now, 2, "remind_2")}

check("24h includes lesson in 3h", in_3h in due_24, due_24)
check("24h includes lesson in 1h", in_1h in due_24, due_24)
check("24h excludes lesson in 30h", in_30h not in due_24, due_24)
check("2h excludes lesson in 3h", in_3h not in due_2, due_2)
check("2h includes lesson in 1h", in_1h in due_2, due_2)
check("skips clients without telegram", no_telegram not in due_24, due_24)

with db.session() as conn:
    reminders.mark_reminded(conn, in_1h, "remind_24")
with db.session() as conn:
    due_again = {row["id"] for row in reminders.due_lessons(conn, now, 24, "remind_24")}
check("reminded lesson is not repeated", in_1h not in due_again, due_again)

with db.session() as conn:
    row = conn.execute(
        """SELECT l.*, c.name AS client_name, co.name AS coach_name FROM lessons l
           JOIN clients c ON c.id = l.client_id JOIN coaches co ON co.id = l.coach_id
           WHERE l.id = ?""", (in_3h,)
    ).fetchone()
text = reminders.reminder_text(row, now)
check("reminder text has time and coach", "Тренер: Анна" in text and row["start"] in text, text)
check("keyboard callback carries lesson id", reminders.confirm_keyboard_data(5, "yes") == "cf:5:yes")

print()
print("FAILED:", len(FAILS), FAILS if FAILS else "")
sys.exit(1 if FAILS else 0)
