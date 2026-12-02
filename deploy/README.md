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
