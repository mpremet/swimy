"""Один контейнер: API и бот в одном процессе.

Нужен для бесплатных PaaS, где отдельный фоновый воркер не дают (Render,
Hugging Face Spaces и подобные). Если TELEGRAM_BOT_TOKEN не задан, поднимается
только API.

    python start.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import time


def spawn(args: list[str]) -> subprocess.Popen:
    return subprocess.Popen(args, env=os.environ.copy())


def main() -> int:
    port = os.environ.get("PORT", "8000")
    api = spawn([
        sys.executable, "-m", "uvicorn", "backend.main:app",
        "--host", "0.0.0.0", "--port", str(port),
    ])
    print(f"api on :{port}", flush=True)

    bot = None
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        env_bot = os.environ.copy()
        # Render сам сообщает публичный адрес — бот возьмёт его для кнопки Mini App.
        if not env_bot.get("WEBAPP_URL") and env_bot.get("RENDER_EXTERNAL_URL"):
            env_bot["WEBAPP_URL"] = env_bot["RENDER_EXTERNAL_URL"]
        bot = subprocess.Popen([sys.executable, "-m", "bot.main"], env=env_bot)
        print("bot started", flush=True)
    else:
        print("TELEGRAM_BOT_TOKEN не задан — бот выключен", flush=True)

    try:
        while True:
            code = api.poll()
            if code is not None:
                print(f"api exited with {code}", flush=True)
                return code
            if bot is not None and bot.poll() is not None:
                print("bot exited, restarting in 3s", flush=True)
                time.sleep(3)
                bot = spawn([sys.executable, "-m", "bot.main"])
            time.sleep(2)
    finally:
        if bot is not None:
            bot.terminate()
        api.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
