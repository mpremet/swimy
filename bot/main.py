"""Telegram bot: reminders, confirmation buttons, notifications to the coach.

Run:  python -m bot.main
Env:  TELEGRAM_BOT_TOKEN, WEBAPP_URL (https://... for the Mini App button),
      SWIM_DB (optional path to sqlite file)
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
                           MenuButtonWebApp, Message, WebAppInfo)

from backend import client_invites, clock, db, invites

from . import reminders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("swim-bot")

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
# Render сам подставляет публичный адрес сервиса — этого достаточно, чтобы
# кнопка Mini App заработала без ручной настройки.
WEBAPP_URL = (os.environ.get("WEBAPP_URL")
              or os.environ.get("RENDER_EXTERNAL_URL") or "").strip()
CHECK_EVERY = int(os.environ.get("REMINDER_INTERVAL", "300"))


def app_keyboard() -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL.startswith("https://"):
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Открыть журнал тренировок", web_app=WebAppInfo(url=WEBAPP_URL)),
    ]])


def confirm_keyboard(lesson_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Буду", callback_data=reminders.confirm_keyboard_data(lesson_id, "yes")),
        InlineKeyboardButton(text="❌ Не смогу", callback_data=reminders.confirm_keyboard_data(lesson_id, "no")),
    ]])


def whois(tg_id: int) -> tuple[str, dict | None]:
    with db.session() as conn:
        coach = conn.execute("SELECT * FROM coaches WHERE tg_id = ?", (tg_id,)).fetchone()
        if coach:
            return "coach", dict(coach)
        client = conn.execute("SELECT * FROM clients WHERE tg_id = ?", (tg_id,)).fetchone()
        if client:
            return "client", dict(client)
    return "unknown", None


def lesson_with_names(conn, lesson_id: int):
    return conn.execute(
        """SELECT l.*, c.name AS client_name, c.tg_id AS client_tg,
                  co.name AS coach_name, co.tg_id AS coach_tg
           FROM lessons l
           JOIN clients c ON c.id = l.client_id
           JOIN coaches co ON co.id = l.coach_id
           WHERE l.id = ?""",
        (lesson_id,),
    ).fetchone()


def register_handlers(dp: Dispatcher, bot: Bot) -> None:
    async def accept_invite(message: Message, token: str) -> None:
        tg = message.from_user
        name = (tg.full_name or "Тренер").strip()
        with db.session() as conn:
            result = invites.claim(conn, token, tg.id, name, tg.username)
        if result == invites.OK:
            await message.answer(
                f"Свими: {name}, вы подключены как тренер.\n\n"
                "Внутри: расписание дня, остатки занятий, оплаты и цены.\n"
                "Чтобы добавить клиента, попросите его написать этому боту и пришлите "
                "его Telegram ID в карточку клиента.",
                reply_markup=app_keyboard(),
            )
        elif result == invites.ALREADY:
            await message.answer("Вы уже в системе. Откройте журнал кнопкой ниже.",
                                 reply_markup=app_keyboard())
        elif result == invites.USED:
            await message.answer("Это приглашение уже использовано. Попросите новое.")
        else:
            await message.answer("Приглашение не найдено. Попросите новое.")

    def become_first_owner(message: Message) -> bool:
        """Первый, кто написал боту на пустой базе, становится владельцем."""
        with db.session() as conn:
            if conn.execute("SELECT COUNT(*) AS n FROM coaches").fetchone()["n"]:
                return False
            tg = message.from_user
            conn.execute(
                "INSERT INTO coaches (tg_id, name, username, is_owner) VALUES (?, ?, ?, 1)",
                (tg.id, (tg.full_name or "Тренер").strip(), tg.username),
            )
        return True

    async def accept_client_invite(message: Message, token: str) -> None:
        tg = message.from_user
        coach_name = ""
        with db.session() as conn:
            result = client_invites.claim(conn, token, tg.id, tg.username)
            if result == client_invites.OK:
                client = client_invites.client_by_tg(conn, tg.id)
                if client:
                    coach = conn.execute(
                        "SELECT name FROM coaches WHERE id = ?", (client["coach_id"],)
                    ).fetchone()
                    coach_name = coach["name"] if coach else ""
        if result == client_invites.OK:
            await message.answer(
                "Свими | Мои тренировки.\n\n"
                f"Вы подключены к тренеру {coach_name}.\n"
                "Здесь видно, сколько занятий осталось, и можно подтвердить ближайшее.",
                reply_markup=app_keyboard(),
            )
        elif result == client_invites.ALREADY:
            await message.answer("Вы уже в системе. Откройте журнал кнопкой ниже.",
                                 reply_markup=app_keyboard())
        elif result == client_invites.BUSY:
            await message.answer("Эта карточка уже привязана к другому Telegram. Попросите тренера проверить.")
        elif result == client_invites.USED:
            await message.answer("Ссылка уже использована. Попросите тренера прислать новую.")
        else:
            await message.answer("Приглашение не найдено. Попросите тренера прислать новое.")

    @dp.message(CommandStart())
    async def on_start(message: Message) -> None:
        parts = (message.text or "").split(maxsplit=1)
        payload = parts[1].strip() if len(parts) > 1 else ""
        if payload.startswith("inv_"):
            await accept_invite(message, payload[4:])
            return
        if payload.startswith("cli_"):
            await accept_client_invite(message, payload[4:])
            return

        role, person = whois(message.from_user.id)
        if role == "unknown":
            if become_first_owner(message):
                await message.answer(
                    "Свими — журнал тренировок.\n\n"
                    "Вы первый здесь, поэтому аккаунт владельца создан для вас: "
                    "доступны кабинет тренера и админка.\n\n"
                    "Откройте журнал кнопкой ниже.",
                    reply_markup=app_keyboard(),
                )
                return
            await message.answer(
                "Свими — журнал тренировок.\n\n"
                "Вы ещё не привязаны. Передайте тренеру свой Telegram ID "
                f"<code>{message.from_user.id}</code>, и он добавит вас в журнал."
            )
            return
        name = person["name"].split(" ")[0]
        if role == "coach":
            text = (f"Здравствуйте, {name}! 👋\n\n"
                    "Свими — ваш журнал тренировок: расписание дня, остатки занятий и оплаты.")
        else:
            text = (f"Здравствуйте, {name}! 👋\n\n"
                    "Свими | Мои тренировки: здесь видно, сколько занятий осталось, "
                    "и можно подтвердить ближайшее.")
        keyboard = app_keyboard()
        await message.answer(text, reply_markup=keyboard)

    @dp.callback_query(F.data.startswith("cf:"))
    async def on_confirm(callback: CallbackQuery) -> None:
        try:
            _, raw_id, answer = callback.data.split(":")
            lesson_id = int(raw_id)
        except ValueError:
            await callback.answer("Некорректная кнопка", show_alert=False)
            return

        status = "confirmed" if answer == "yes" else "declined"
        with db.session() as conn:
            lesson = conn.execute(
                "SELECT * FROM lessons WHERE id = ? AND client_id = ("
                "SELECT id FROM clients WHERE tg_id = ?)",
                (lesson_id, callback.from_user.id),
            ).fetchone()
            if not lesson:
                await callback.answer("Занятие не найдено", show_alert=True)
                return
            conn.execute(
                "UPDATE lessons SET confirm = ?, confirm_at = ? WHERE id = ?",
                (status, clock.now().isoformat(timespec="seconds"), lesson_id),
            )
            full = lesson_with_names(conn, lesson_id)

        await callback.answer("Спасибо, тренер увидит ответ")
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
            suffix = "✅ Записал: вы будете." if status == "confirmed" else "❌ Записал: вас не будет."
            await callback.message.answer(suffix)
        except Exception:  # message may be too old to edit
            pass

        if full and full["coach_tg"]:
            when = reminders.human_when(full["date"], full["start"])
            if status == "declined":
                text = f"⚠️ {full['client_name']} не сможет прийти {when}.\nОкно освободилось."
            else:
                text = f"✅ {full['client_name']} подтвердил(а) тренировку {when}."
            try:
                await bot.send_message(full["coach_tg"], text)
            except Exception as exc:
                log.warning("cannot notify coach %s: %s", full["coach_tg"], exc)


async def reminder_loop(bot: Bot) -> None:
    log.info("reminder loop started, interval %ss", CHECK_EVERY)
    while True:
        try:
            now = clock.now()
            for flag, hours in (("remind_24", 24), ("remind_2", 2)):
                with db.session() as conn:
                    due = reminders.due_lessons(conn, now, hours, flag)
                    for row in due:
                        text = reminders.reminder_text(row, now)
                        try:
                            await bot.send_message(
                                row["client_tg"], text,
                                reply_markup=confirm_keyboard(row["id"]),
                            )
                            reminders.mark_reminded(conn, row["id"], flag)
                            log.info("reminder %s sent to %s", flag, row["client_tg"])
                        except Exception as exc:
                            log.warning("reminder failed for lesson %s: %s", row["id"], exc)
        except Exception:
            log.exception("reminder loop error")
        await asyncio.sleep(CHECK_EVERY)


async def main() -> None:
    if not TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")
    db.init_db()
    bot = Bot(token=TOKEN)
    dp = Dispatcher()
    register_handlers(dp, bot)
    try:
        me = await bot.get_me()
        with db.session() as conn:
            db.set_meta(conn, "bot_username", me.username)
        log.info("bot username: @%s", me.username)
        if WEBAPP_URL.startswith("https://"):
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Открыть Свими",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            )
            log.info("menu button -> %s", WEBAPP_URL)
    except Exception:
        log.exception("cannot set up bot profile")
    asyncio.create_task(reminder_loop(bot))
    log.info("bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
