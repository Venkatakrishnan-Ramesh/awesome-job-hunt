"""YC source: hiring companies -> founders + engineering roles from public company pages."""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field

from .http import fetch

HIRING_URL = "https://yc-oss.github.io/api/companies/hiring.json"
COMPANY_URL = "https://www.ycombinator.com/companies/{slug}"
DATA_PAGE_RE = re.compile(r'data-page="([^"]+)"')
FOUNDING_RE = re.compile(r"\b(founding|first)\b", re.I)


@dataclass(frozen=True)
class Founder:
    name: str
    title: str
    linkedin: str
    twitter: str


@dataclass(frozen=True)
class Role:
    title: str
    url: str
    location: str
    salary: str
    equity: str
    visa: str
    min_experience: str

    @property
    def is_founding(self) -> bool:
        return bool(FOUNDING_RE.search(self.title))


@dataclass(frozen=True)
class YCLead:
    company: str
    slug: str
    batch: str
    team_size: int
    location: str
    one_liner: str
    website: str
    founders: tuple[Founder, ...]
    roles: tuple[Role, ...] = field(default_factory=tuple)

    @property
    def founding_roles(self) -> tuple[Role, ...]:
        return tuple(r for r in self.roles if r.is_founding)


def list_hiring(max_team: int) -> list[dict]:
    """Hiring YC companies with a known team size at or below max_team."""
    companies = json.loads(fetch(HIRING_URL, cache_hours=24))
    return [
        c for c in companies
        if c.get("team_size") and c["team_size"] <= max_team and c.get("status") == "Active"
    ]


def parse_company_page(page_html: str) -> dict:
    """Extract the Inertia data-page props from a YC company page."""
    match = DATA_PAGE_RE.search(page_html)
    if not match:
        raise ValueError("no data-page payload on YC company page")
    return json.loads(html.unescape(match.group(1)))["props"]


def _founders(props: dict) -> tuple[Founder, ...]:
    return tuple(
        Founder(
            name=f.get("full_name") or "",
            title=f.get("title") or "",
            linkedin=f.get("linkedin_url") or "",
            twitter=f.get("twitter_url") or "",
        )
        for f in props.get("company", {}).get("founders") or []
        if f.get("is_active", True)
    )


def _eng_roles(props: dict) -> tuple[Role, ...]:
    return tuple(
        Role(
            title=(j.get("title") or "").strip(),
            url="https://www.ycombinator.com" + (j.get("url") or ""),
            location=j.get("location") or "",
            salary=j.get("salaryRange") or "",
            equity=j.get("equityRange") or "",
            visa=j.get("visa") or "",
            min_experience=j.get("minExperience") or "",
        )
        for j in props.get("jobPostings") or []
        if j.get("role") == "eng" and "intern" not in (j.get("title") or "").lower()
    )


def build_lead(company: dict, props: dict) -> YCLead:
    return YCLead(
        company=company["name"],
        slug=company["slug"],
        batch=company.get("batch") or "",
        team_size=company["team_size"],
        location=company.get("all_locations") or "",
        one_liner=company.get("one_liner") or "",
        website=company.get("website") or "",
        founders=_founders(props),
        roles=_eng_roles(props),
    )


def collect(max_team: int, log=print) -> list[YCLead]:
    """Fetch every candidate company page (cached) and keep those with eng roles."""
    leads: list[YCLead] = []
    companies = list_hiring(max_team)
    log(f"YC: {len(companies)} hiring companies with team <= {max_team}")
    for i, company in enumerate(companies, 1):
        try:
            props = parse_company_page(fetch(COMPANY_URL.format(slug=company["slug"])))
        except Exception as exc:  # one bad page must not kill the run
            log(f"  skip {company['slug']}: {exc}")
            continue
        lead = build_lead(company, props)
        if lead.roles and lead.founders:
            leads.append(lead)
        if i % 50 == 0:
            log(f"  {i}/{len(companies)} pages, {len(leads)} leads")
    return leads
