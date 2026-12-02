"""Резервная копия базы.

    python scripts/backup.py                 # в backups/, хранить 14 копий
    python scripts/backup.py --keep 30 --out /srv/backups

Копия снимается через sqlite backup API, поэтому её можно делать на живой базе.
"""
from __future__ import annotations

import argparse
import pathlib
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Бэкап базы журнала тренера")
    parser.add_argument("--out", default="backups", help="куда складывать копии")
    parser.add_argument("--keep", type=int, default=14, help="сколько копий хранить")
    args = parser.parse_args()

    if not db.DB_PATH.exists():
        print(f"Нет базы: {db.DB_PATH}")
        return 1

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"swim-{time.strftime('%Y-%m-%d_%H%M%S')}.db"

    source = sqlite3.connect(db.DB_PATH)
    try:
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()

    copies = sorted(out.glob("swim-*.db"))
    for old in copies[:-max(args.keep, 1)]:
        old.unlink()

    kept = min(len(copies), max(args.keep, 1))
    print(f"Бэкап: {target} ({target.stat().st_size} байт), хранится копий: {kept}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
