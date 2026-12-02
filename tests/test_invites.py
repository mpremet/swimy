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

# --- приглашение клиента в бот ---
from backend import client_invites  # noqa: E402

with db.session() as conn:
    conn.execute("INSERT INTO clients (coach_id, name) VALUES (1, 'Клиент Один')")
    conn.execute("INSERT INTO clients (coach_id, name) VALUES (1, 'Клиент Два')")
    conn.execute("UPDATE clients SET tg_id = 7100 WHERE id = 2")
    conn.execute("INSERT INTO client_invites (token, client_id) VALUES ('cli-a', 1)")
    conn.execute("INSERT INTO client_invites (token, client_id) VALUES ('cli-b', 2)")

with db.session() as conn:
    linked = client_invites.claim(conn, "cli-a", 5000)
check("client invite links telegram", linked == client_invites.OK, linked)

with db.session() as conn:
    row = conn.execute("SELECT tg_id FROM clients WHERE id = 1").fetchone()
check("client got telegram id", row["tg_id"] == 5000, dict(row) if row else None)

with db.session() as conn:
    again = client_invites.claim(conn, "cli-a", 5001)
check("client invite is one-time", again == client_invites.USED, again)

with db.session() as conn:
    already = client_invites.claim(conn, "cli-a", 5000)
check("known client cannot claim again", already == client_invites.ALREADY, already)

with db.session() as conn:
    busy = client_invites.claim(conn, "cli-b", 7200)
check("linked client rejects new telegram", busy == client_invites.BUSY, busy)

with db.session() as conn:
    missing_client = client_invites.claim(conn, "nope", 7300)
check("unknown client token rejected", missing_client == client_invites.NOT_FOUND, missing_client)

print()
print("FAILED:", len(FAILS), FAILS if FAILS else "")
sys.exit(1 if FAILS else 0)
