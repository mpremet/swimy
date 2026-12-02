"""Держит тестовый стенд живым: API + HTTPS-туннель + бот.

Одна команда вместо трёх терминалов:

    python scripts/serve_public.py

Что делает:
1. поднимает API на 127.0.0.1:PORT (по умолчанию 8110);
2. поднимает туннель tunnelmole и вычитывает из его вывода https-адрес;
3. переставляет кнопку Mini App у бота на этот адрес;
4. запускает бота с правильным WEBAPP_URL;
5. следит за всеми тремя: упал туннель — берёт новый адрес, обновляет кнопку
   и перезапускает бота; упал API или бот — перезапускает.

Текущий адрес пишется в public-url.txt и печатается в консоль.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL_FILE = ROOT / "public-url.txt"
URL_RE = re.compile(r"https://[a-z0-9-]+\.tunnelmole\.net")
MENU_TEXT = "Открыть Свими"


def load_env_file() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def log(message: str) -> None:
    print(time.strftime("%H:%M:%S"), message, flush=True)


def start_api(port: str) -> subprocess.Popen:
    log(f"api -> 127.0.0.1:{port}")
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app",
         "--host", "127.0.0.1", "--port", port, "--log-level", "warning"],
        cwd=ROOT,
    )


def start_tunnel(port: str) -> tuple[subprocess.Popen, str | None]:
    log("туннель: запускаю tunnelmole")
    if os.name == "nt":
        command = ["cmd", "/c", "npx", "-y", "tunnelmole", port]
    else:
        command = ["npx", "-y", "tunnelmole", port]
    process = subprocess.Popen(
        command,
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    deadline = time.time() + 90
    while time.time() < deadline:
        line = process.stdout.readline()
        if not line:
            if process.poll() is not None:
                break
            continue
        match = URL_RE.search(line)
        if match:
            return process, match.group(0)
    return process, None


def set_menu_button(url: str, token: str) -> None:
    payload = {
        "menu_button": {
            "type": "web_app",
            "text": MENU_TEXT,
            "web_app": {"url": url + "/"},
        }
    }
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/setChatMenuButton",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=20).read()
        log(f"кнопка бота -> {url}/")
    except Exception as exc:  # сеть или неверный токен
        log(f"не смог обновить кнопку: {exc}")


def start_bot(url: str) -> subprocess.Popen:
    env = os.environ.copy()
    env["WEBAPP_URL"] = url + "/"
    log(f"бот -> {url}/")
    return subprocess.Popen([sys.executable, "-m", "bot.main"], cwd=ROOT, env=env)


def stop(process: subprocess.Popen | None) -> None:
    if not process or process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True)
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    load_env_file()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Нужен TELEGRAM_BOT_TOKEN — в окружении или в .env")
        return 1

    port = os.environ.get("PORT", "8110").strip() or "8110"
    os.environ.setdefault("APP_TIMEZONE", "Europe/Moscow")

    api = None
    tunnel = None
    bot = None
    try:
        api = start_api(port)
        tunnel, url = start_tunnel(port)
        if not url:
            print("Туннель не выдал адрес — проверьте интернет и npx tunnelmole")
            return 1

        URL_FILE.write_text(url + "\n", encoding="utf-8")
        log(f"публичный адрес: {url}")
        set_menu_button(url, token)
        bot = start_bot(url)

        while True:
            time.sleep(5)

            if tunnel.poll() is not None:
                log("туннель упал — поднимаю новый")
                tunnel, url = start_tunnel(port)
                if url:
                    URL_FILE.write_text(url + "\n", encoding="utf-8")
                    log(f"новый адрес: {url}")
                    set_menu_button(url, token)
                    stop(bot)
                    bot = start_bot(url)

            if api.poll() is not None:
                log("api упал — перезапускаю")
                api = start_api(port)

            if bot.poll() is not None:
                log("бот упал — перезапускаю")
                bot = start_bot(url)
    except KeyboardInterrupt:
        log("останавливаюсь")
        return 0
    finally:
        stop(bot)
        stop(tunnel)
        stop(api)


if __name__ == "__main__":
    raise SystemExit(main())
