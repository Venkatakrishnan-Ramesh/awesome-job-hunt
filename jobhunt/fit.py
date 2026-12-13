"""Fit gate: decide GO / STRETCH / SKIP for a role before spending an application on it.

    python -m jobhunt.fit jd.txt --title "Senior Security Engineer" --location "Berlin, Germany" \
        --facts private/facts.json

Born from a batch of eight fast rejections: Senior/Lead security roles abroad, needing sponsorship,
asking for hands-on skills the resume did not show. Applicant tracking systems reject that
combination at the resume screen. The profile lives in facts.json["fit_profile"].

Sponsorship offered only to some candidates ("for exceptional candidates", "case by case") is STRETCH,
not GO: a role with that wording rejected a GO-rated application the same day.

Exit codes: 0 GO, 1 STRETCH (human decides, prefer a warm intro), 2 SKIP (do not apply cold).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SKIP_TITLES = re.compile(r"\b(lead|staff|principal|head|director|manager|architect)\b", re.I)
SENIOR_TITLES = re.compile(r"\b(senior|sr\.?)\s", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2})?\s*(?:\+\s*)?(?:years|yrs)", re.I)
NO_SPONSOR = re.compile(
    r"(right to work|no (?:visa )?sponsorship|unable to sponsor|cannot sponsor|not (?:able to )?sponsor|"
    r"must be (?:eligible|authori[sz]ed) to work|eu citizens? only|existing work permit)", re.I)
SPONSOR = re.compile(r"(visa sponsorship|sponsor(?:ship)? (?:is )?available|we sponsor|relocation (?:support|package|assistance))", re.I)
SPONSOR_LINE = re.compile(r"sponsor|relocat|visa", re.I)
# Sponsorship offered only to some candidates: a screen applicants with 3 years rarely clear.
RESTRICTED = re.compile(
    r"(exceptional|exceptionally|outstanding|top (?:talent|candidates?)|top[- ]tier|the right (?:candidate|person|fit)s?|"
    r"select(?:ed)? candidates?|highly[- ]qualified|case[- ]by[- ]case|limited (?:cases|circumstances)|"
    r"may be (?:available|offered|considered)|where possible|when possible)", re.I)
SENIOR_YEARS = 5
LEVEL_SKIP_GAP = 3  # required years at least this far above yours: skip
LEVEL_STRETCH_GAP = 1


@dataclass(frozen=True)
class Profile:
    years: float
    home_country: str
    needs_visa_abroad: bool = True
    gaps: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Assessment:
    verdict: str  # GO | STRETCH | SKIP
    reasons: list[str]


def _required_years(jd: str) -> int | None:
    found = [int(m.group(1)) for m in YEARS.finditer(jd)]
    return max(found) if found else None


def _level(title: str, jd: str, p: Profile) -> tuple[list[str], list[str]]:
    skip, stretch = [], []
    if SKIP_TITLES.search(title):
        skip.append(f"title '{title}' is above individual-contributor mid level")
    elif SENIOR_TITLES.search(title + " ") and p.years < SENIOR_YEARS:
        stretch.append(f"Senior title with {p.years:g} years (Senior usually means {SENIOR_YEARS}+)")
    need = _required_years(jd)
    if need is not None and need - p.years >= LEVEL_SKIP_GAP:
        skip.append(f"asks {need}+ years, you have {p.years:g}")
    elif need is not None and need - p.years > LEVEL_STRETCH_GAP:
        stretch.append(f"asks {need}+ years, you have {p.years:g}")
    return skip, stretch


def _visa(title: str, jd: str, location: str, p: Profile) -> tuple[list[str], list[str]]:
    abroad = bool(location) and p.home_country.lower() not in location.lower()
    if not (abroad and p.needs_visa_abroad):
        return [], []
    if NO_SPONSOR.search(jd):
        return ["requires existing work authorization; you need sponsorship"], []
    restricted = [ln for ln in jd.splitlines() if SPONSOR_LINE.search(ln) and RESTRICTED.search(ln)]
    if restricted:
        return [], ["sponsorship is restricted ('" + restricted[0].strip()[:80] + "'); expect to need a strong edge or a warm intro"]
    if SPONSOR.search(jd):
        return [], []
    if SENIOR_TITLES.search(title + " "):
        return ["Senior role abroad with no stated sponsorship: sponsors reserve visas for clear over-qualification"], []
    return [], ["abroad and the ad is silent on visa sponsorship; confirm before applying"]


def _gaps(jd: str, p: Profile) -> list[str]:
    hits = [g for g in p.gaps if re.search(rf"\b{re.escape(g)}\b", jd, re.I)]
    return [f"JD asks for {', '.join(hits)}, listed as gaps in your profile"] if hits else []


def assess(title: str, jd: str, profile: Profile, location: str = "") -> Assessment:
    lskip, lstretch = _level(title, jd, profile)
    vskip, vstretch = _visa(title, jd, location, profile)
    skip = lskip + vskip
    stretch = lstretch + vstretch + _gaps(jd, profile)
    if skip:
        return Assessment("SKIP", skip + stretch)
    if stretch:
        return Assessment("STRETCH", stretch)
    return Assessment("GO", [])


def load_profile(facts_path: Path) -> Profile:
    data = json.loads(Path(facts_path).read_text()).get("fit_profile")
    if not data:
        raise ValueError(f"no fit_profile in {facts_path}; see facts/facts.example.json")
    return Profile(years=float(data["years"]), home_country=data["home_country"],
                   needs_visa_abroad=bool(data.get("needs_visa_abroad", True)), gaps=list(data.get("gaps", [])))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobhunt.fit", description=__doc__.splitlines()[0])
    ap.add_argument("jd", type=Path, help="job description as plain text")
    ap.add_argument("--title", required=True)
    ap.add_argument("--location", default="")
    ap.add_argument("--facts", type=Path, default=Path("private/facts.json"))
    args = ap.parse_args(argv)
    try:
        profile = load_profile(args.facts)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    result = assess(args.title, args.jd.read_text(errors="replace"), profile, args.location)
    print(result.verdict)
    for reason in result.reasons:
        print(f"  - {reason}")
    if result.verdict != "GO":
        print("  -> do not apply cold; get a warm intro (founder/hiring manager) or ask the human", file=sys.stderr)
    return {"GO": 0, "STRETCH": 1, "SKIP": 2}[result.verdict]


if __name__ == "__main__":
    raise SystemExit(main())
