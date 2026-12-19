"""Tiny CSV application tracker, so every agent writes to one ledger.

    python -m jobhunt.tracker add "GetCrux" "Founding Engineer" --channel yc-waas --status applied --link URL
    python -m jobhunt.tracker list [--status applied]
    python -m jobhunt.tracker stats
    python -m jobhunt.tracker html [--out private/tracker.html]
    python -m jobhunt.tracker kanban [--out private/kanban.html]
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


# Kanban view: one lane per status, in pipeline order. Closed lanes sit at the far right.
COLUMNS = (
    ("drafted", "Drafted", "Written, not sent"),
    ("outreach", "Outreach", "Waiting on a person"),
    ("applied", "Applied", "In the pile"),
    ("interview", "Interview", "Talking"),
    ("offer", "Offer", "On the table"),
    ("blocked", "Blocked", "Needs a decision"),
    ("rejected", "Rejected", "Closed"),
    ("withdrawn", "Withdrawn", "Closed"),
)
FOLLOW_UP_AFTER_DAYS = 7
FOLLOW_UP_STATUSES = ("outreach", "applied")

_KANBAN_CSS = """
:root{--paper:#f2eee5;--lane:#e9e4d8;--card:#fffdf8;--ink:#1d1b17;--muted:#6f6a5e;--rule:#d9d3c4;--flag:#b3401e}
@media (prefers-color-scheme:dark){:root{--paper:#161512;--lane:#1f1d19;--card:#26231e;--ink:#ece7da;--muted:#a29b8a;--rule:#38342c;--flag:#f08a63}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:14px/1.45 "Noto Sans",system-ui,sans-serif}
header{max-width:1500px;margin:0 auto;padding:28px 20px 12px}
h1{font:400 34px/1.05 "Noto Serif",Georgia,serif;margin:0;letter-spacing:-.01em}
.sub{color:var(--muted);margin:6px 0 16px}
.tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.tools input{flex:1 1 240px;max-width:380px;padding:9px 12px;border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:8px;font:inherit}
.tools input:focus-visible,.chip:focus-visible,.card a:focus-visible,summary:focus-visible{outline:2px solid var(--flag);outline-offset:2px}
.chip{border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:999px;padding:6px 12px;cursor:pointer;font:12px ui-monospace,"JetBrains Mono",monospace;text-transform:uppercase;letter-spacing:.06em}
.chip[aria-pressed=true]{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.board{display:flex;gap:14px;align-items:flex-start;max-width:1500px;margin:0 auto;padding:8px 20px 40px;overflow-x:auto}
.lane{flex:1 1 200px;min-width:168px;background:var(--lane);border-radius:10px;border-top:4px solid var(--c);max-height:calc(100vh - 150px);display:flex;flex-direction:column}
.lane.is-empty{flex:0 0 124px;min-width:124px}
.lane.is-empty .empty{padding:10px 6px;font-size:11px}
.lane h2{margin:0;padding:12px 14px 2px;font:700 13px ui-monospace,"JetBrains Mono",monospace;text-transform:uppercase;letter-spacing:.09em;display:flex;justify-content:space-between;align-items:baseline}
.lane h2 .n{font-variant-numeric:tabular-nums;color:var(--c)}
.lane p.hint{margin:0;padding:0 14px 10px;color:var(--muted);font-size:12px}
.cards{padding:0 10px 12px;overflow-y:auto;display:grid;grid-template-columns:minmax(0,1fr);gap:8px}
.card{background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:10px 12px;min-width:0;overflow-wrap:anywhere;transition:transform .12s ease}
.card:hover{transform:translateY(-1px)}
.card .top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 8px;color:var(--muted);font:11px ui-monospace,"JetBrains Mono",monospace;text-transform:uppercase;letter-spacing:.05em}
.card h3{margin:4px 0 0;font:600 15px/1.25 "Noto Serif",Georgia,serif}
.card .role{margin:2px 0 0;color:var(--muted)}
.card a{color:inherit;text-decoration-color:var(--rule);text-underline-offset:3px}
.flag{display:inline-block;margin-top:8px;padding:2px 8px;border:1px solid var(--flag);color:var(--flag);border-radius:999px;font:700 11px ui-monospace,"JetBrains Mono",monospace;text-transform:uppercase;letter-spacing:.05em}
details{margin-top:8px}summary{cursor:pointer;color:var(--muted);font-size:12px}
details p{margin:6px 0 0;font-size:13px;color:var(--muted);overflow-wrap:anywhere}
.empty{padding:14px;color:var(--muted);font-size:12px;text-align:center}
[hidden]{display:none!important}
@media (max-width:720px){.board{flex-direction:column;overflow-x:visible}.lane,.lane.is-empty{flex:1 1 auto;width:100%;max-height:none}}
@media (prefers-reduced-motion:reduce){.card{transition:none}.card:hover{transform:none}}
"""

_KANBAN_JS = """
const q=document.getElementById("q"),chips=[...document.querySelectorAll(".chip")];let ch="";
function apply(){const t=q.value.trim().toLowerCase();
  document.querySelectorAll(".lane").forEach(l=>{let n=0;
    l.querySelectorAll(".card").forEach(c=>{const ok=(!t||c.dataset.q.includes(t))&&(!ch||c.dataset.ch===ch);c.hidden=!ok;if(ok)n++});
    l.querySelector(".n").textContent=n;l.querySelector(".empty").hidden=n>0})}
q.addEventListener("input",apply);
chips.forEach(b=>b.addEventListener("click",()=>{ch=b.dataset.ch;chips.forEach(x=>x.setAttribute("aria-pressed",x===b));apply()}));
"""


def _age_days(date: str, today: str) -> int | None:
    try:
        return (dt.date.fromisoformat(today) - dt.date.fromisoformat(date)).days
    except ValueError:
        return None


def _age_label(days: int | None) -> str:
    if days is None:
        return ""
    return "today" if days <= 0 else f"{days}d ago"


def _card(a: Application, today: str) -> str:
    e = html.escape
    days = _age_days(a.date, today)
    role = f'<a href="{e(a.link)}">{e(a.role)}</a>' if a.link else e(a.role)
    stale = a.status in FOLLOW_UP_STATUSES and days is not None and days >= FOLLOW_UP_AFTER_DAYS
    flag = f'<span class="flag">Follow up &middot; {days}d</span>' if stale else ""
    notes = f"<details><summary>Notes</summary><p>{e(a.notes)}</p></details>" if a.notes else ""
    blob = e(f"{a.company} {a.role} {a.channel} {a.notes}".lower())
    return (
        f'<article class="card" data-ch="{e(a.channel)}" data-q="{blob}">'
        f'<div class="top"><span>{e(a.channel)}</span><time datetime="{e(a.date)}">{e(a.date)} &middot; {_age_label(days)}</time></div>'
        f'<h3>{e(a.company)}</h3><p class="role">{role}</p>{flag}{notes}</article>'
    )


def render_kanban(apps: list[Application], today: str | None = None) -> str:
    """Self-contained kanban board: a lane per status, newest card first, stale outreach flagged, live search + channel filter."""
    today = today or _today()
    e = html.escape
    lanes = []
    for status, title, hint in COLUMNS:
        mine = sorted((a for a in apps if a.status == status), key=lambda x: x.date, reverse=True)
        cards = "".join(_card(a, today) for a in mine)
        lanes.append(
            f'<section class="lane{" is-empty" if not mine else ""}" data-col="{status}" style="--c:{STATUS_COLORS[status]}">'
            f'<h2>{title} <span class="n">{len(mine)}</span></h2><p class="hint">{hint}</p>'
            f'<div class="cards">{cards}<div class="empty"{" hidden" if mine else ""}>Nothing here</div></div></section>'
        )
    channels = sorted({a.channel for a in apps if a.channel})
    chips = '<button class="chip" data-ch="" aria-pressed="true">All</button>' + "".join(
        f'<button class="chip" data-ch="{e(c)}" aria-pressed="false">{e(c)}</button>' for c in channels
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Job hunt board</title>'
        f"<style>{_KANBAN_CSS}</style></head><body><header><h1>Job hunt board</h1>"
        f'<p class="sub">{len(apps)} tracked &middot; follow-up flag after {FOLLOW_UP_AFTER_DAYS} days &middot; generated {e(today)}</p>'
        f'<div class="tools"><input id="q" type="search" placeholder="Search company, role, notes" aria-label="Search cards">{chips}</div></header>'
        f'<main class="board">{"".join(lanes)}</main><script>{_KANBAN_JS}</script></body></html>'
    )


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
    k = sub.add_parser("kanban")
    k.add_argument("--out", type=Path, default=Path("private/kanban.html"))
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
    elif args.cmd == "kanban":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_kanban(load(args.db)))
        print(f"wrote {args.out}")
    else:
        s = stats(load(args.db))
        print("by status: ", s["status"])
        print("by channel:", s["channel"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
