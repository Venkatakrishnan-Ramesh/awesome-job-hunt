"""Rank leads and write leads.csv + leads.md."""
from __future__ import annotations

import csv
from pathlib import Path

from .hn import HNLead
from .yc import YCLead

CSV_FIELDS = [
    "source", "company", "founder", "founder_title", "linkedin", "twitter", "contact",
    "role", "role_url", "location", "salary", "equity", "visa", "team_size", "batch",
    "one_liner", "founding_role",
]


def yc_rank(lead: YCLead) -> tuple:
    """Founding-titled roles first, then smaller teams, then newer batches."""
    return (not lead.founding_roles, lead.team_size, lead.batch[::-1])


def yc_rows(leads: list[YCLead]) -> list[dict]:
    rows = []
    for lead in sorted(leads, key=yc_rank):
        role = (lead.founding_roles or lead.roles)[0]
        for f in lead.founders:
            rows.append({
                "source": "yc", "company": lead.company, "founder": f.name,
                "founder_title": f.title, "linkedin": f.linkedin, "twitter": f.twitter,
                "contact": "", "role": role.title, "role_url": role.url,
                "location": role.location or lead.location, "salary": role.salary,
                "equity": role.equity, "visa": role.visa, "team_size": lead.team_size,
                "batch": lead.batch, "one_liner": lead.one_liner,
                "founding_role": "yes" if role.is_founding else "",
            })
    return rows


def hn_rows(leads: list[HNLead]) -> list[dict]:
    return [{
        "source": "hn", "company": h.company, "founder": f"HN: {h.hn_user}",
        "founder_title": "", "linkedin": "", "twitter": "",
        "contact": ", ".join(h.emails), "role": "founding/first engineer (see post)",
        "role_url": h.post_url, "location": "remote" if h.remote else "",
        "salary": "", "equity": "", "visa": h.visa, "team_size": "", "batch": "",
        "one_liner": h.headline, "founding_role": "yes",
    } for h in leads]


def write_csv(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def _md_cell(value) -> str:
    return str(value).replace("|", "/").replace("\n", " ")


def write_md(yc: list[YCLead], hn: list[HNLead], path: Path) -> None:
    lines = ["# Founder leads", ""]
    founding = [l for l in yc if l.founding_roles]
    lines += [f"YC companies with eng roles: {len(yc)} ({len(founding)} with a founding-titled role). "
              f"HN founding-engineer posts: {len(hn)}.", "", "## YC", "",
              "| Company | Team | Batch | Role | Pay / equity | Visa | Founders |",
              "|---|---|---|---|---|---|---|"]
    for lead in sorted(yc, key=yc_rank):
        role = (lead.founding_roles or lead.roles)[0]
        founders = "; ".join(
            f"{f.name} ({f.title})" + (f" [in]({f.linkedin})" if f.linkedin else "")
            + (f" [x]({f.twitter})" if f.twitter else "")
            for f in lead.founders
        )
        lines.append(
            f"| [{_md_cell(lead.company)}]({lead.website}) — {_md_cell(lead.one_liner)} "
            f"| {lead.team_size} | {_md_cell(lead.batch)} | [{_md_cell(role.title)}]({role.url}) "
            f"| {_md_cell(role.salary)} {_md_cell(role.equity)} | {_md_cell(role.visa)} | {founders} |"
        )
    lines += ["", "## HN Who is hiring", "", "| Company | Poster | Contact | Remote | Visa |", "|---|---|---|---|---|"]
    for h in hn:
        lines.append(
            f"| [{_md_cell(h.company)}]({h.post_url}) | [{h.hn_user}](https://news.ycombinator.com/user?id={h.hn_user}) "
            f"| {_md_cell(', '.join(h.emails))} | {'yes' if h.remote else ''} | {h.visa} |"
        )
    path.write_text("\n".join(lines) + "\n")
