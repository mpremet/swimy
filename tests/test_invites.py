"""Проверки приглашений тренеров (без Telegram и без сервера)."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from backend import db, invites  # noqa: E402

FAILS = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        FAILS.append(name)


tmp = pathlib.Path(tempfile.mkdtemp()) / "invites.db"
db.DB_PATH = tmp
db.init_db()

with db.session() as conn:
    conn.execute("INSERT INTO coaches (tg_id, name) VALUES (100, 'Владелец')")
    conn.execute(
        "INSERT INTO invites (token, note, created_by) VALUES ('tok-1', 'Первый', 1)"
    )

with db.session() as conn:
    result = invites.claim(conn, "tok-1", 500, "Новый Тренер", "new_coach")
check("invite creates coach", result == invites.OK, result)

with db.session() as conn:
    coach = conn.execute("SELECT * FROM coaches WHERE tg_id = 500").fetchone()
    invite = conn.execute("SELECT * FROM invites WHERE token = 'tok-1'").fetchone()
check("coach record exists", coach is not None and coach["name"] == "Новый Тренер", coach)
check("invite marked used",
      invite["used_at"] is not None and invite["used_by_tg"] == 500, dict(invite) if invite else None)

with db.session() as conn:
    again = invites.claim(conn, "tok-1", 501, "Второй")
check("same invite cannot be reused", again == invites.USED, again)

with db.session() as conn:
    duplicate = invites.claim(conn, "tok-1", 500, "Он же")
check("existing user keeps single role", duplicate == invites.ALREADY, duplicate)

with db.session() as conn:
    missing = invites.claim(conn, "nope", 600, "Кто-то")
check("unknown token rejected", missing == invites.NOT_FOUND, missing)

with db.session() as conn:
    conn.execute("INSERT INTO invites (token, note, created_by) VALUES ('tok-2', 'Второй', 1)")
with db.session() as conn:
    second = invites.claim(conn, "tok-2", 600, "  ", "")
    fallback_name = conn.execute("SELECT name FROM coaches WHERE tg_id = 600").fetchone()["name"]
check("empty name falls back", second == invites.OK and fallback_name == "Тренер",
      f"{second} / {fallback_name}")

print()
print("FAILED:", len(FAILS), FAILS if FAILS else "")
sys.exit(1 if FAILS else 0)
