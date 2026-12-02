"""Smoke test for the API against a running server.

По умолчанию бьётся в локальный стенд на 8110, но адрес можно переопределить:

    $env:SWIM_TEST_URL="http://127.0.0.1:8111/api"

Тесты меняют данные, поэтому запускайте их против отдельной базы:
поднимите сервер с `SWIM_DB` на временном файле и предварительно засейте его.
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("SWIM_TEST_URL", "http://127.0.0.1:8110/api").rstrip("/")
FAILS = []


def call(path, method="GET", body=None, tg=1001):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Debug-Tg", str(tg))
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        FAILS.append(name)


status, me = call("/me")
check("me coach", status == 200 and me["role"] == "coach", me)

status, day = call("/coach/day?date=2026-12-02")
check("day has 4 lessons", status == 200 and len(day["lessons"]) == 4, day)
check("collected only own coach", day["totals"]["collected"] == 2000.0, day["totals"])

ivan = next(c for c in call("/coach/clients")[1]["clients"] if c["name"] == "Иван Петров")
start_balance = ivan["balance"]

status, created = call("/coach/lessons", "POST", {
    "client_id": ivan["id"], "date": "2026-12-02", "start": "13:30", "duration": 45,
    "kind": "package", "amount": 1500,
})
check("create lesson", status == 201 and created["end"] == "14:15", created)
lesson_id = created["id"]

status, after = call(f"/coach/clients/{ivan['id']}")
check("planned lesson does not consume", after["client"]["balance"] == start_balance, after["client"])

status, patched = call(f"/coach/lessons/{lesson_id}", "PATCH", {"status": "done"})
check("done consumes one", patched["client"]["balance"] == start_balance - 1, patched)

status, patched = call(f"/coach/lessons/{lesson_id}", "PATCH", {"status": "planned"})
check("back to planned refunds", patched["client"]["balance"] == start_balance, patched)

status, patched = call(f"/coach/lessons/{lesson_id}", "PATCH", {"status": "done", "paid": True, "amount": 1500})
check("paid keeps balance", patched["client"]["balance"] == start_balance - 1 and patched["paid"], patched)

status, payments = call("/coach/payments?month=2026-12")
check("payment recorded", any(p["lesson_id"] == lesson_id for p in payments["payments"]), payments["total"])

status, pkg = call(f"/coach/clients/{ivan['id']}/packages", "POST",
                   {"lessons_total": 4, "price": 9000, "purchased_at": "2026-12-02"})
check("package adds 4", pkg["balance"] == start_balance + 3, pkg)

status, deleted = call(f"/coach/lessons/{lesson_id}", "DELETE")
check("delete lesson", status == 200, deleted)
status, after = call(f"/coach/clients/{ivan['id']}")
check("balance restored after delete", after["client"]["balance"] == start_balance + 4, after["client"])

# Another coach must not see Anna's clients
status, other_day = call("/coach/day?date=2026-12-02", tg=1002)
check("other coach isolated", status == 200 and len(other_day["lessons"]) == 2, other_day)

status, forbidden = call(f"/coach/clients/{ivan['id']}", tg=1002)
check("cross-coach client blocked", status == 404, (status, forbidden))

# Client role
status, client_me = call("/client/me", tg=2001)
check("client me", status == 200 and client_me["client"]["name"] == "Иван Петров", client_me.get("detail"))

next_lesson = client_me["next_lesson"]
if next_lesson:
    status, confirmed = call(f"/client/lessons/{next_lesson['id']}/confirm", "POST",
                             {"status": "confirmed"}, tg=2001)
    check("client confirms", status == 200 and confirmed["status"] == "confirmed", confirmed)

status, client_me2 = call("/client/me", tg=2002)
check("client cannot confirm foreign lesson",
      call(f"/client/lessons/{next_lesson['id']}/confirm", "POST", {"status": "declined"}, tg=2002)[0] == 404,
      "")

status, guest = call("/coach/day", tg=999999)
check("unknown tg rejected", status == 403, (status, guest))

# Payments: cash or card, debt allocation, credit
status, clients = call("/coach/clients")
ivan = next(c for c in clients["clients"] if c["name"] == "Иван Петров")
debt_before = ivan["debt"]
check("client has debt", debt_before > 0, ivan)

status, pay = call("/coach/payments", "POST",
                   {"client_id": ivan["id"], "amount": debt_before, "method": "cash",
                    "paid_at": "2026-12-02"})
check("payment accepted", status == 201 and pay["credit"] == 0, pay)

status, after_pay = call(f"/coach/clients/{ivan['id']}")
check("payment closes debt", after_pay["client"]["debt"] == 0, after_pay["client"])

status, pay2 = call("/coach/payments", "POST",
                    {"client_id": ivan["id"], "amount": 5000, "method": "card",
                     "paid_at": "2026-12-02"})
check("overpayment kept as credit", status == 201 and pay2["credit"] == 5000, pay2)

status, payments = call("/coach/payments?month=2026-12")
check("method is stored", any(p["method"] == "card" for p in payments["payments"]),
      payments["payments"][:3])

status, day3 = call("/coach/day?date=2026-12-03")
lesson = next(l for l in day3["lessons"] if not l["paid"] and l["amount"] > 0)
status, res = call("/coach/payments", "POST",
                   {"client_id": lesson["client"]["id"], "lesson_id": lesson["id"],
                    "amount": lesson["amount"], "method": "card"})
check("payment for a lesson", status == 201, res)
status, day4 = call("/coach/day?date=2026-12-03")
check("lesson marked paid",
      next(l for l in day4["lessons"] if l["id"] == lesson["id"])["paid"] is True, "")

# Rates by duration
status, rates = call("/coach/rates")
check("rates seeded", status == 200 and len(rates["rates"]) == 4, rates)

status, created_rate = call("/coach/rates", "POST", {"duration": 75, "price": 2500})
check("rate added", status == 201 and created_rate["duration"] == 75, created_rate)

status, duplicate = call("/coach/rates", "POST", {"duration": 75, "price": 3000})
check("duplicate duration rejected", status == 409, duplicate)

status, updated_rate = call(f"/coach/rates/{created_rate['id']}", "PATCH", {"price": 2600})
check("rate price updated", status == 200 and updated_rate["price"] == 2600, updated_rate)

status, forbidden_rate = call("/coach/rates", "GET", tg=2001)
check("client cannot read rates", status == 403, forbidden_rate)

status, deleted_rate = call(f"/coach/rates/{created_rate['id']}", "DELETE")
check("rate deleted", status == 200, deleted_rate)

status, after_rates = call("/coach/rates")
check("rates back to four", len(after_rates["rates"]) == 4, after_rates)

# Admin: owner only, invites, stats
status, overview = call("/admin/overview?month=2026-12")
check("admin overview", status == 200 and overview["coaches"] == 2, overview)
check("admin revenue counted", overview["revenue_month"] > 0, overview)
check("admin knows bot username", overview["bot_username"] == "swim_coach_bot", overview)

status, coaches_stats = call("/admin/coaches?month=2026-12")
check("admin coaches list", status == 200 and len(coaches_stats["coaches"]) == 2, coaches_stats)
check("coach revenue computed",
      all("revenue_month" in c for c in coaches_stats["coaches"]), "")

status, all_clients = call("/admin/clients")
check("admin clients with contacts",
      status == 200 and all("phone" in c and "coach_name" in c for c in all_clients["clients"]),
      all_clients["clients"][:1])

status, not_admin = call("/admin/overview", tg=1002)
check("non-owner coach blocked", status == 403, not_admin)

status, created_invite = call("/admin/invites", "POST", {"note": "тест"})
check("invite created",
      status == 201 and created_invite["link"].startswith("https://t.me/"), created_invite)
check("invite has qr", bool(created_invite["qr"]) and created_invite["qr"].startswith("data:image/png"), "")

status, invite_list = call("/admin/invites")
check("invite listed", any(i["id"] == created_invite["id"] for i in invite_list["invites"]), "")
used_invite = next(i for i in invite_list["invites"] if i["used_at"])
status, delete_used = call(f"/admin/invites/{used_invite['id']}", "DELETE")
check("used invite cannot be deleted", status == 409, delete_used)

status, qr_resp = call(f"/admin/invites/{created_invite['id']}/qr")
check("invite qr endpoint", status == 200 and qr_resp["qr"].startswith("data:image/png"), "")

status, delete_invite = call(f"/admin/invites/{created_invite['id']}", "DELETE")
check("unused invite deleted", status == 200, delete_invite)

# Приглашение клиента в бот
status, clients_list = call("/coach/clients")
free_client = next(c for c in clients_list["clients"] if not c["tg_id"])
status, client_invite = call(f"/coach/clients/{free_client['id']}/invite", "POST", {})
check("client invite created",
      status == 201 and "start=cli_" in (client_invite.get("link") or ""), client_invite)
check("client invite has qr", bool(client_invite.get("qr")), "")

linked_client = next(c for c in clients_list["clients"] if c["tg_id"])
status, linked_error = call(f"/coach/clients/{linked_client['id']}/invite", "POST", {})
check("linked client cannot be invited", status == 409, linked_error)

print()
print("FAILED:", len(FAILS), FAILS if FAILS else "")
sys.exit(1 if FAILS else 0)
