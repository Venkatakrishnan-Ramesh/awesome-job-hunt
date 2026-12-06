"""Paths, candidate constraints and board list.

Data lives in $HUNT_DATA (default ~/hunter). Candidate constraints (years, excluded companies) come from
the repo's private/facts.json "fit_profile", the same profile the fit gate (jobhunt.fit) uses.
"""
import json
import os
from pathlib import Path

DATA = Path(os.environ.get("HUNT_DATA", Path.home() / "hunter"))
POSTINGS = DATA / "postings"
RESUMES = DATA / "resumes"
OUT_RESUMES = RESUMES / "tailored"
STATE = DATA / "state.json"
PROFILE = DATA / "profile.json"
FACTS = RESUMES / "facts.json"
RAW_JOBS = DATA / "jobs_raw.json"

PLUGIN = Path.home() / ".claude/plugins/cache/hunter-skill/hunter-skill/1.0.0/skills"
JOBS_PY = PLUGIN / "hunter-scout" / "jobs.py"
ATS_PY = PLUGIN / "hunter-resume" / "ats.py"

REPO = Path(__file__).resolve().parents[1]
FIT_FACTS = Path(os.environ.get("HUNT_FACTS", REPO / "private" / "facts.json"))


def _fit_profile() -> dict:
    try:
        return json.loads(FIT_FACTS.read_text()).get("fit_profile") or {}
    except (OSError, ValueError):
        return {}


_FIT = _fit_profile()
YEARS = float(_FIT.get("years", 2.0))  # set fit_profile.years in private/facts.json
STRETCH_YEARS = 1.0     # up to this many years short still shows as a stretch
SEARCH_DAYS = 45
POLITE_DELAY = 1.2      # seconds between posting fetches

# Boards verified live on 2026-10-22 in addition to the plugin's bundled boards.json.
EXTRA_BOARDS = {
    "Harness": "greenhouse:harnessinc", "Rubrik": "greenhouse:rubrik", "Grafana Labs": "greenhouse:grafanalabs",
    "Canonical": "greenhouse:canonical", "CircleCI": "greenhouse:circleci", "Wiz": "greenhouse:wizinc",
    "Meesho": "lever:meesho", "CRED": "lever:cred", "Zeta": "lever:zeta", "Druva": "greenhouse:druva",
    "HackerRank": "greenhouse:hackerrank", "Elastic": "greenhouse:elastic", "New Relic": "greenhouse:newrelic",
    "Okta": "greenhouse:okta", "Zscaler": "greenhouse:zscaler", "Celonis": "greenhouse:celonis",
    "HighRadius": "greenhouse:highradius", "Netskope": "greenhouse:netskope", "Toast": "greenhouse:toast",
    "Commvault": "greenhouse:commvault", "Sumo Logic": "greenhouse:sumologic", "PubMatic": "greenhouse:pubmatic",
    "Paytm": "lever:paytm", "InMobi": "greenhouse:inmobi", "Careem": "greenhouse:careem",
}
EXCLUDED_COMPANIES = {c.lower() for c in _FIT.get("exclude_companies", [])}  # e.g. your current employer

