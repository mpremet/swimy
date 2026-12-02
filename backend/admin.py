"""Административная команда: создать первого тренера.

Без этого на чистой базе войти некому: приложение привязывает пользователя
Telegram к записи тренера или клиента по tg_id.

    python -m backend.admin add-coach --tg 123456789 --name "Анна Смирнова" --username anna_swim
    python -m backend.admin list
"""
from __future__ import annotations

import argparse
import sys

from . import db


def add_coach(args: argparse.Namespace) -> int:
    with db.session() as conn:
        existing = conn.execute("SELECT id FROM coaches WHERE tg_id = ?", (args.tg,)).fetchone()
        if existing:
            print(f"Тренер с tg_id {args.tg} уже существует (id {existing['id']})")
            return 1
        cur = conn.execute(
            "INSERT INTO coaches (tg_id, name, username, phone, is_owner) VALUES (?, ?, ?, ?, ?)",
            (args.tg, args.name, args.username, args.phone, 1 if args.owner else 0),
        )
        print(f"Тренер добавлен: id {cur.lastrowid}, {args.name}")
    return 0


def list_people() -> int:
    with db.session() as conn:
        coaches = conn.execute("SELECT id, tg_id, name, username FROM coaches ORDER BY id").fetchall()
        clients = conn.execute("SELECT id, tg_id, name FROM clients ORDER BY id").fetchall()
    if not coaches and not clients:
        print("База пуста")
        return 1
    for row in coaches:
        print(f"тренер  id={row['id']} tg={row['tg_id']} {row['name']} @{row['username'] or '—'}")
    for row in clients:
        print(f"клиент  id={row['id']} tg={row['tg_id'] or '—'} {row['name']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backend.admin", description="Управление журналом тренера")
    sub = parser.add_subparsers(dest="cmd", required=True)

    coach = sub.add_parser("add-coach", help="создать тренера")
    coach.add_argument("--tg", type=int, required=True, help="Telegram ID тренера")
    coach.add_argument("--name", required=True)
    coach.add_argument("--username", help="ник в Telegram без @")
    coach.add_argument("--phone")
    coach.add_argument("--owner", action="store_true", help="пометить как владельца")

    sub.add_parser("list", help="показать тренеров и клиентов")

    args = parser.parse_args(argv)
    db.init_db()
    if args.cmd == "add-coach":
        return add_coach(args)
    return list_people()


if __name__ == "__main__":
    sys.exit(main())
