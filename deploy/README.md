# Деплой

Два пути: Docker (проще) и обычный VPS с systemd (если Docker не нужен).
В обоих случаях нужен домен и токен бота: Telegram открывает Mini App только по https.

## 1. Подготовка (общая часть)

1. Бот у [@BotFather](https://t.me/BotFather) → `/newbot` → сохраните токен.
2. Домен (или поддомен), направленный A-записью на сервер.
3. Заполните `.env` в корне проекта:

```env
TELEGRAM_BOT_TOKEN=123456789:AA...
WEBAPP_URL=https://swim.example.com/
DOMAIN=swim.example.com
```

4. У бота включите кнопку Mini App:

```
/setmenubutton → выберите бота → «Открыть журнал» → https://swim.example.com/
```

## 2. Вариант A: Docker

```bash
docker compose up -d --build
docker compose exec api python -m backend.admin add-coach \
  --tg 123456789 --name "Анна Смирнова" --username anna_swim
```

Проверка:

```bash
curl -s https://swim.example.com/api/health
docker compose logs -f api bot
```

Caddy сам получит сертификат Let's Encrypt, когда домен уже указывает на сервер.
База лежит в томе `swim-data`, переживает перезапуск контейнеров.

## 3. Вариант B: VPS + systemd

```bash
apt install -y python3-venv caddy
git clone <репозиторий> /opt/swimcoach && cd /opt/swimcoach
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

cp .env.example .env        # заполнить токен и домен
cp deploy/swimcoach-api.service deploy/swimcoach-bot.service /etc/systemd/system/
# в Caddyfile подставить свой домен
cp deploy/Caddyfile /etc/caddy/Caddyfile

systemctl daemon-reload
systemctl enable --now swimcoach-api swimcoach-bot caddy
```

Первый тренер:

```bash
.venv/bin/python -m backend.admin add-coach --tg 123456789 --name "Анна Смирнова"
```

## 3.5. Быстрый тест без сервера

Если нужен HTTPS «здесь и сейчас», поднимаем приложение локально и отдаём наружу
туннелем. Telegram пускает по такому адресу, пока туннель жив.

```bash
# 1) API
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8110

# 2) туннель (отдельный терминал) — печатает https-адрес
npx -y tunnelmole 8110

# 3) бот с этим адресом
export WEBAPP_URL="https://выданный-адрес.tunnelmole.net/"
export TELEGRAM_BOT_TOKEN="123456:AA..."
python -m bot.main
```

Что важно знать про туннель:

- адрес живёт, пока запущен процесс, и меняется при перезапуске;
- после смены адреса обновите `WEBAPP_URL` и меню-кнопку бота
  (`setChatMenuButton`), иначе кнопка будет открывать старый адрес;
- это тест, а не хостинг: ноутбук должен быть включён.

Проверка: `curl https://адрес/api/health` → `{"ok":true,"dev_mode":false}`.

## 3.6. Бесплатный Render

В репозитории есть `render.yaml` и `start.py`: один контейнер поднимает API и бота
вместе (на бесплатном плане отдельных воркеров нет).

1. Залейте репозиторий на GitHub.
2. Render → **New → Blueprint** → выберите репозиторий, Render прочитает `render.yaml`.
3. В переменных среды впишите `TELEGRAM_BOT_TOKEN` и `WEBAPP_URL`
   (адрес вида `https://swimy.onrender.com/`, появится после первого деплоя).
4. Первый, кто напишет боту `/start` на пустой базе, станет владельцем.

Ограничения бесплатного плана, про которые лучше знать заранее:

- сервис засыпает после ~15 минут без запросов и просыпается при обращении;
- диск эфемерный — база обнулится при перезапуске и деплое;
- для реальной работы нужен платный диск или VPS (варианты A и B).

## 4. После запуска

- Тренер открывает бота и попадает в свой кабинет.
- Клиент пишет боту `/start`, получает свой Telegram ID, тренер вписывает его
  в карточку клиента — после этого работают напоминания.
- Проверить связи: `python -m backend.admin list`.
- Дымовая проверка стенда:

```bash
python scripts/smoke.py https://swim.example.com
```

Она проверяет health, отдачу страницы и стилей, закрытый вход без Telegram
и то, что демо-вход выключен. Локально, где демо-режим разрешён, запускайте
с флагом `--dev-ok`.

### Часовой пояс

Сервер в Docker живёт в UTC. Чтобы «сегодня» и напоминания совпадали с
реальным днём тренера, задайте в `.env`:

```env
APP_TIMEZONE=Europe/Moscow
```

Без переменной приложение считает время по Москве.

## 5. Обслуживание

Бэкап снимается скриптом, копия делается через sqlite backup API, поэтому её
можно снимать на живой базе:

```bash
python scripts/backup.py --keep 14            # в backups/
python scripts/backup.py --keep 30 --out /srv/backups
```

Раз в сутки по cron:

```cron
0 3 * * * cd /opt/swimcoach && .venv/bin/python scripts/backup.py --keep 14
```

В Docker — та же команда внутри контейнера:

```bash
docker compose exec api python scripts/backup.py --out /data/backups --keep 14
```

Восстановление: остановить сервисы, положить копию вместо `data/swim.db`
(или `/data/swim.db` в томе), запустить снова.

Логи: `docker compose logs -f` или `journalctl -u swimcoach-api -f`.

## 6. Проверка перед раздачей

- `https://ваш-домен/api/health` → `{"ok":true,"dev_mode":false}`.
  Если `dev_mode: true` — вход открыт по заголовку, остановитесь и задайте
  `TELEGRAM_BOT_TOKEN`: на таком стенде данные может читать кто угодно.
- `python scripts/smoke.py https://ваш-домен` — все проверки PASS.
- В Telegram: бот → кнопка «Открыть журнал» → экран «Сегодня».
- Отметить занятие, добавить оплату, открыть «Цены».
- Админка (иконка щита) → «Приглашения» → QR ведёт в бота.
