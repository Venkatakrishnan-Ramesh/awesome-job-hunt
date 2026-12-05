"""Tiny CSV application tracker, so every agent writes to one ledger.

    python -m jobhunt.tracker add "GetCrux" "Founding Engineer" --channel yc-waas --status applied --link URL
    python -m jobhunt.tracker list [--status applied]
    python -m jobhunt.tracker stats
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
from collections import Counter
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

DEFAULT_DB = Path("private/applications.csv")
STATUSES = ("drafted", "applied", "outreach", "interview", "offer", "rejected", "withdrawn", "blocked")


def _today() -> str:
    return dt.date.today().isoformat()


@dataclass(frozen=True)
class Application:
    company: str
    role: str
    channel: str  # e.g. yc-waas, email, linkedin, workday, greenhouse
    status: str
    date: str = field(default_factory=_today)
    link: str = ""
    notes: str = ""


FIELDS = [f.name for f in fields(Application)]


def load(db: Path) -> list[Application]:
    if not Path(db).exists():
        return []
    with Path(db).open(newline="") as fh:
        return [Application(**{k: row.get(k, "") for k in FIELDS}) for row in csv.DictReader(fh)]


def add(db: Path, app: Application) -> Application:
    if app.status not in STATUSES:
        raise ValueError(f"unknown status {app.status!r}; use one of {', '.join(STATUSES)}")
    key = (app.company.strip().lower(), app.role.strip().lower())
    if any((a.company.strip().lower(), a.role.strip().lower()) == key for a in load(db)):
        raise ValueError(f"already tracked: {app.company} / {app.role}")
    db = Path(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    new_file = not db.exists()
    with db.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(asdict(app))
    return app


def stats(apps: list[Application]) -> dict[str, dict[str, int]]:
    return {"status": dict(Counter(a.status for a in apps)), "channel": dict(Counter(a.channel for a in apps))}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobhunt.tracker")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("company")
    a.add_argument("role")
    a.add_argument("--channel", required=True)
    a.add_argument("--status", default="applied", choices=STATUSES)
    a.add_argument("--link", default="")
    a.add_argument("--notes", default="")
    ls = sub.add_parser("list")
    ls.add_argument("--status", choices=STATUSES)
    sub.add_parser("stats")
    args = ap.parse_args(argv)

    if args.cmd == "add":
        try:
            add(args.db, Application(args.company, args.role, args.channel, args.status, link=args.link, notes=args.notes))
        except ValueError as exc:
            ap.error(str(exc))
        print(f"tracked: {args.company} / {args.role} [{args.status}]")
    elif args.cmd == "list":
        for x in load(args.db):
            if not args.status or x.status == args.status:
                print(f"{x.date}  {x.status:<10} {x.channel:<10} {x.company} / {x.role}  {x.link}")
    else:
        s = stats(load(args.db))
        print("by status: ", s["status"])
        print("by channel:", s["channel"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
