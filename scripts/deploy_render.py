"""Деплой на Render через API.

Нужны:
  RENDER_API_KEY      — Render → Account Settings → API Keys
  TELEGRAM_BOT_TOKEN  — токен бота
  REPO_URL            — публичный git-репозиторий с этим кодом

    python scripts/deploy_render.py --repo https://github.com/user/swimy --dry-run
    python scripts/deploy_render.py --repo https://github.com/user/swimy

Скрипт создаёт web-сервис на бесплатном плане, прописывает переменные
и запускает деплой, затем ждёт, пока сервис ответит на /api/health.
Если Render поменяет схему, ошибка будет видна сразу — тогда деплой
делается через дашборд, см. deploy/RENDER.md.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.render.com/v1"
SERVICE_NAME = "swimy"


def request(method: str, path: str, key: str, payload: dict | list | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            body = response.read().decode()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()
        raise SystemExit(f"Render API {method} {path} -> {exc.code}\n{detail}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Создать сервис на Render и задеплоить")
    parser.add_argument("--repo", default=os.environ.get("REPO_URL", ""),
                        help="публичный git-репозиторий")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--region", default="frankfurt")
    parser.add_argument("--plan", default="free")
    parser.add_argument("--dry-run", action="store_true", help="показать запросы без отправки")
    args = parser.parse_args()

    key = os.environ.get("RENDER_API_KEY", "").strip()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not args.repo:
        print("Нужен --repo https://github.com/<логин>/<репозиторий>")
        return 1
    if not args.dry_run and (not key or not token):
        print("Нужны RENDER_API_KEY и TELEGRAM_BOT_TOKEN в окружении")
        return 1

    service_payload = {
        "type": "web_service",
        "name": SERVICE_NAME,
        "repo": args.repo,
        "branch": args.branch,
        "autoDeploy": "yes",
        "serviceDetails": {
            "env": "docker",
            "region": args.region,
            "plan": args.plan,
            "healthCheckPath": "/api/health",
            "envSpecificDetails": {"dockerCommand": "python start.py"},
        },
    }
    env_vars = [
        {"key": "TELEGRAM_BOT_TOKEN", "value": token},
        {"key": "APP_TIMEZONE", "value": "Europe/Moscow"},
        {"key": "SWIM_DB", "value": "/data/swim.db"},
    ]

    if args.dry_run:
        print("POST /services")
        print(json.dumps(service_payload, indent=2, ensure_ascii=False))
        print("\nPUT /services/{id}/env-vars")
        print(json.dumps(env_vars, indent=2, ensure_ascii=False))
        return 0

    status, owners = request("GET", "/owners?limit=1", key)
    if not owners:
        print("В аккаунте Render нет владельца — создайте аккаунт в дашборде")
        return 1
    owner_id = owners[0]["owner"]["id"]
    service_payload["ownerId"] = owner_id
    print(f"владелец: {owner_id}")

    status, created = request("POST", "/services", key, service_payload)
    service = created.get("service", created)
    service_id = service["id"]
    print(f"сервис создан: {service_id}")

    request("PUT", f"/services/{service_id}/env-vars", key, env_vars)
    print("переменные записаны")

    request("POST", f"/services/{service_id}/deploys", key, {"clearCache": "do_not_clear"})
    print("деплой запущен, ждём сборку…")

    deadline = time.time() + 15 * 60
    url = None
    while time.time() < deadline:
        time.sleep(20)
        status, data = request("GET", f"/services/{service_id}", key)
        service = data.get("service", data)
        details = service.get("serviceDetails") or {}
        url = details.get("url") or url
        status_text = service.get("suspended") or ""
        print(f"  … {time.strftime('%H:%M:%S')} url={url}")
        if url:
            try:
                with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=15) as response:
                    if response.status == 200:
                        print(f"\nГотово: {url}")
                        print("Проверьте: бот должен ответить на /start, кнопка меню уже настроена.")
                        return 0
            except Exception:
                pass
    print("Не дождался healthcheck за 15 минут — проверьте логи в дашборде")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
