"""Tiny CSV application tracker, so every agent writes to one ledger.

    python -m jobhunt.tracker add "GetCrux" "Founding Engineer" --channel yc-waas --status applied --link URL
    python -m jobhunt.tracker list [--status applied]
    python -m jobhunt.tracker stats
    python -m jobhunt.tracker html [--out private/tracker.html]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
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


STATUS_COLORS = {
    "drafted": "#8a8f98", "applied": "#2f6fdb", "outreach": "#7a4fd6", "interview": "#c27c0e",
    "offer": "#1f9d55", "rejected": "#c0392b", "withdrawn": "#6b7280", "blocked": "#b45309",
}

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Job Hunt Tracker</title>
<style>
:root{{--bg:#f6f5f2;--card:#fff;--ink:#1c2329;--muted:#66707a;--rule:#e2e0db}}
@media (prefers-color-scheme:dark){{:root{{--bg:#14171a;--card:#1d2125;--ink:#e8eaed;--muted:#9aa3ad;--rule:#2c3238}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 "Noto Sans",system-ui,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:28px 16px 48px}}
h1{{font:400 30px/1.1 "Noto Serif",Georgia,serif;margin:0 0 4px}}.sub{{color:var(--muted);margin:0 0 20px}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}}
.chip{{border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:999px;padding:6px 12px;cursor:pointer;font:inherit}}
.chip b{{font-variant-numeric:tabular-nums}}.chip[aria-pressed=true]{{outline:2px solid currentColor}}
.wrap{{overflow-x:auto;background:var(--card);border:1px solid var(--rule);border-radius:10px}}
table{{width:100%;border-collapse:collapse;min-width:720px}}th,td{{text-align:left;padding:10px 12px;border-bottom:1px solid var(--rule);vertical-align:top}}
th{{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:700}}
tr:last-child td{{border-bottom:0}}td.date{{white-space:nowrap;font-variant-numeric:tabular-nums;color:var(--muted)}}
.badge{{display:inline-block;padding:2px 9px;border-radius:999px;color:#fff;font-size:12px;font-weight:600}}
.co{{font-weight:700}}.notes{{color:var(--muted);font-size:13px}}a{{color:inherit}}
</style></head><body><main>
<h1>Job hunt tracker</h1><p class="sub">{total} tracked &middot; generated {generated}</p>
<div class="chips"><button class="chip" data-f="" aria-pressed="true">All <b>{total}</b></button>{chips}</div>
<div class="wrap"><table><thead><tr><th>Date</th><th>Status</th><th>Company</th><th>Role</th><th>Channel</th><th>Notes</th></tr></thead>
<tbody>{rows}</tbody></table></div></main>
<script>
document.querySelectorAll(".chip").forEach(b=>b.addEventListener("click",()=>{{
  document.querySelectorAll(".chip").forEach(x=>x.setAttribute("aria-pressed",x===b));
  const f=b.dataset.f;document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!!f&&r.dataset.s!==f);
}}));
</script></body></html>
"""


def render_html(apps: list[Application]) -> str:
    """Self-contained HTML page: newest first, status filter chips, every value escaped."""
    e = html.escape
    counts = stats(apps)["status"]
    chips = "".join(
        f'<button class="chip" data-f="{s}" style="color:{STATUS_COLORS[s]}">{s} <b>{counts[s]}</b></button>'
        for s in STATUSES if counts.get(s)
    )
    rows = []
    for a in sorted(apps, key=lambda x: x.date, reverse=True):
        role = f'<a href="{e(a.link)}">{e(a.role)}</a>' if a.link else e(a.role)
        color = STATUS_COLORS.get(a.status, "#6b7280")
        rows.append(
            f'<tr data-s="{e(a.status)}"><td class="date">{e(a.date)}</td>'
            f'<td><span class="badge" style="background:{color}">{e(a.status)}</span></td>'
            f'<td class="co">{e(a.company)}</td><td>{role}</td><td>{e(a.channel)}</td><td class="notes">{e(a.notes)}</td></tr>'
        )
    return _PAGE.format(total=len(apps), generated=_today(), chips=chips, rows="".join(rows))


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
    a.add_argument("--date", default="", help="YYYY-MM-DD (default: today)")
    ls = sub.add_parser("list")
    ls.add_argument("--status", choices=STATUSES)
    sub.add_parser("stats")
    h = sub.add_parser("html")
    h.add_argument("--out", type=Path, default=Path("private/tracker.html"))
    args = ap.parse_args(argv)

    if args.cmd == "add":
        try:
            date = args.date or _today()
            dt.date.fromisoformat(date)
            add(args.db, Application(args.company, args.role, args.channel, args.status, date=date, link=args.link, notes=args.notes))
        except ValueError as exc:
            ap.error(str(exc))
        print(f"tracked: {args.company} / {args.role} [{args.status}]")
    elif args.cmd == "list":
        for x in load(args.db):
            if not args.status or x.status == args.status:
                print(f"{x.date}  {x.status:<10} {x.channel:<10} {x.company} / {x.role}  {x.link}")
    elif args.cmd == "html":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_html(load(args.db)))
        print(f"wrote {args.out}")
    else:
        s = stats(load(args.db))
        print("by status: ", s["status"])
        print("by channel:", s["channel"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
