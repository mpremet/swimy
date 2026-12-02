"""Проверки подписи Telegram initData (без сервера и без сети).

Именно этой проверкой закрыт вход в проде: без валидной подписи API
не отдаёт данные. Тест собирает initData так же, как это делает Telegram.
"""
import hashlib
import hmac
import json
import pathlib
import sys
import time
from urllib.parse import urlencode

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from backend import auth  # noqa: E402

TOKEN = "123456:TEST_TOKEN"
USER = {"id": 1001, "first_name": "Анна", "username": "anna_swim"}
FAILS = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        FAILS.append(name)


def build_init_data(fields: dict, token: str = TOKEN) -> str:
    data_check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


now = int(time.time())
base_fields = {"auth_date": now, "user": json.dumps(USER, separators=(",", ":"))}

valid = build_init_data(base_fields)
parsed = auth.validate_init_data(valid, TOKEN)
check("валидная подпись принимается", parsed is not None and parsed["id"] == 1001, parsed)

check("другой токен отвергается",
      auth.validate_init_data(valid, "999:OTHER") is None)

tampered_fields = dict(base_fields)
tampered_fields["user"] = json.dumps({"id": 999}, separators=(",", ":"))
check("подмена user ломает подпись",
      auth.validate_init_data(build_init_data(base_fields).replace("1001", "999"), TOKEN) is None)

expired_fields = {"auth_date": now - 200000, "user": json.dumps(USER, separators=(",", ":"))}
check("старая подпись истекает",
      auth.validate_init_data(build_init_data(expired_fields), TOKEN, max_age=86400) is None)

check("без hash отвергается", auth.validate_init_data("auth_date=1&user=%7B%7D", TOKEN) is None)
check("пустая строка отвергается", auth.validate_init_data("", TOKEN) is None)
check("мусор отвергается", auth.validate_init_data("not-a-query", TOKEN) is None)

print()
print("FAILED:", len(FAILS), FAILS if FAILS else "")
sys.exit(1 if FAILS else 0)
