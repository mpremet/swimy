# Деплой на Render (бесплатно)

Render даёт HTTPS-адрес вида `https://swimy.onrender.com` без карты. В репозитории
уже лежат `render.yaml` (Blueprint) и `start.py` — один контейнер поднимает API и бота,
а адрес для кнопки Mini App бот берёт из `RENDER_EXTERNAL_URL` сам.

## Что нужно знать до старта

- Бесплатный сервис **засыпает** после ~15 минут без запросов. Первый заход после сна
  занимает 20–30 секунд — Telegram просто дольше открывает окно.
- Диск **эфемерный**: база обнулится при перезапуске и при каждом деплое. Для теста
  это нормально; для работы нужен платный диск (от $1) или VPS.
- Telegram разрешает **одно подключение бота**. Локальный стенд нужно остановить,
  иначе Render-бот и локальный будут конфликтовать (409).

## Путь А — два ключа, дальше автоматически

1. **GitHub → Personal access token** (classic, галочка `repo`).
2. **Render → Account Settings → API Keys → Create API Key.**

С этими ключами и токеном бота запускается один скрипт:

```bash
export RENDER_API_KEY="rnd_..."
export TELEGRAM_BOT_TOKEN="123456:AA..."
python scripts/deploy_render.py --repo https://github.com/<логин>/swimy
```

Он создаст сервис, пропишет переменные, запустит деплой и дождётся `/api/health`.
Посмотреть, что именно будет отправлено, без ключей:

```bash
python scripts/deploy_render.py --repo https://github.com/<логин>/swimy --dry-run
```

## Путь Б — руками через дашборд

1. Создайте **публичный** репозиторий на GitHub (например `swimy`).
2. Запушьте код:

```bash
cd swimcoach
git remote add origin https://github.com/<логин>/swimy.git
git branch -M main
git push -u origin main
```

3. Render → **New → Blueprint** → выберите репозиторий → **Apply**.
4. В окне переменных впишите `TELEGRAM_BOT_TOKEN` → **Apply**.
5. Дождитесь сборки (3–5 минут). Адрес появится в шапке сервиса.

Остальные переменные (`APP_TIMEZONE`, `SWIM_DB`) уже в `render.yaml`.

## После деплоя

1. Откройте `https://<сервис>.onrender.com/api/health` → должно быть
   `{"ok":true,"dev_mode":false}`.
2. Напишите боту `/start` — на пустой базе вы станете владельцем.
3. Кнопка меню «Открыть Свими» настраивается автоматически при старте бота.
4. Проверка: `python scripts/smoke.py https://<сервис>.onrender.com`.

## Обновления

Пуш в `main` → Render собирает заново. Каждый деплой стирает базу на бесплатном
плане — если данные нужны, подключайте платный диск или переезжайте на VPS
(см. `deploy/README.md`, варианты A и B).
