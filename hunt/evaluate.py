"""Pure decision logic: is a posting worth applying to, given the candidate's years and work authorization?"""
import re

from . import config

FAMILIES = [
    ("appsec", r"product security|application security|appsec|devsecops|software supply chain|supply chain security|ci/cd security"
               r"|secure sdlc|security automation|vulnerability management"),
    ("security", r"devsecops|security engineer|product security|appsec|application security|cloud security|platform security"),
    ("devops", r"devops|platform engineer|site reliability|\bsre\b|infrastructure engineer|build (?:and|&) release|release engineer"
               r"|build engineer|developer productivity|developer experience|ci/cd|cloud engineer|production engineer|infra\b"),
    ("ai", r"ai automation|automation engineer|applied ai|ai engineer|software engineer \(ai|genai|gen ai|llm|agent"),
    ("qa", r"\bsdet\b|software development engineer in test|quality engineer|test automation|qa engineer"),
]
NOISE = re.compile(r"sales|solutions engineer|presales|account|marketing|recruit|welding|manufactur|nozzle|chamber|controls engineer"
                   r"|fpga|embedded|hardware|ios\b|android|mobile|frontend|front-end|designer|people systems|support engineer|escalation"
                   r"|field|gtm|analytics engineer|data scientist|counsel|finance|intern\b|new grad|client platform|chromeos|macos|windows"
                   r"|demo engineer|it systems engineer|corporate enterprise platform", re.I)
LEVEL_TOO_HIGH = re.compile(r"\b(staff|principal|director|manager|head of|lead|architect|distinguished|vp)\b", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?)\b", re.I)

INDIA = re.compile(r"india|bengal|bangalore|pune|hyderabad|hyderbad|chennai|gurgaon|gurugram|noida|mumbai|delhi|kochi|ahmedabad", re.I)
GLOBAL = re.compile(r"global|anywhere|worldwide|apac\b|asia.?pacific", re.I)
COUNTRY_REMOTE = re.compile(r"remote\s*[-,(]?\s*(us|usa|united states|canada|uk|united kingdom|brazil|mexico|poland|germany|spain|"
                            r"australia|japan|europe|emea|amer|latam|ca|ny|nyc|seattle|chicago|austin|dallas|ma)\b|"
                            r"(united states|canada|u\.s\.|us|usa|uk)\s*[-(]?\s*remote", re.I)
HIRE_GLOBALLY = re.compile(r"hire globally|anywhere in the world|work from anywhere|fully remote.{0,40}(world|global|countries)", re.I)
SPONSOR_YES = re.compile(r"(visa sponsorship (is )?(available|provided|offered)|we (will|can|do) sponsor|sponsorship (is )?available"
                         r"|relocation (and|&) visa support|visa support|support (your|with) (visa|relocation))", re.I)
SPONSOR_NO = re.compile(r"(not|unable to|cannot|can't|won't|will not|do not|does not)\s+(be able to\s+)?(provide\s+|offer\s+)?"
                        r"(visa\s+)?sponsor|without (the need for )?(visa )?sponsorship|must (be|have) (legally )?authori[sz]ed"
                        r"|must have (the )?(right|permission) to work|no visa sponsorship"
                        r"|u\.?s\.? person|itar\b|export control|u\.?s\.? citizen|security clearance|top secret", re.I)

_NUM = r"(\d+(?:\.\d+)?)"
YEARS_RE = re.compile(
    _NUM + r"\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*" + _NUM + r"\s*\+?\s*)?(?:years?|yrs?)(?!\s+old)"
    r"(?=[^.\n]{0,60}(experience|exp\b|industry|hands-on|in (?:a |the )?\w|of\b|working|building|professional|relevant|software|engineering))",
    re.I)
MONTHS_RANGE = re.compile(r"(\d+)\s*months?\s*(?:-|–|to)\s*(\d+)\s*years?", re.I)
COMPANY_HISTORY = re.compile(r"(for (more than|over)|over the (past|last)|founded|history|since \d{4})\s*$", re.I)


def family(title):
    if NOISE.search(title) or LEVEL_TOO_HIGH.search(title):
        return None
    for name, pat in FAMILIES:
        if re.search(pat, title, re.I):
            return name
    return None


def years_required(text):
    """Largest minimum-years requirement in the posting, as (years, phrase); (None, None) when not stated."""
    best = (None, None)
    month_spans = [(m.start(), m.end()) for m in MONTHS_RANGE.finditer(text or "")]
    m = MONTHS_RANGE.search(text or "")
    if m:
        best = (int(m.group(1)) / 12.0, m.group(0))
    for m in YEARS_RE.finditer(text or ""):
        if any(a <= m.start() < b for a, b in month_spans):
            continue  # the "1 year" end of a "6 months - 1 year" range
        before = text[max(0, m.start() - 30):m.start()]
        if COMPANY_HISTORY.search(before):
            continue
        lo = float(m.group(1))
        if lo > 20:
            continue
        if best[0] is None or lo > best[0]:
            start = text.rfind("\n", 0, m.start()) + 1
            end = text.find("\n", m.end())
            best = (lo, text[start:end if end != -1 else None].strip(" -•")[:200])
    return best


def sponsorship(text):
    if SPONSOR_NO.search(text or ""):
        return "no"
    if SPONSOR_YES.search(text or ""):
        return "yes"
    return None


def eligibility(location, text):
    """('ok'|'stretch'|'out', reason). Candidate is authorized in India only."""
    loc = location or ""
    if INDIA.search(loc):
        return "ok", "India-based role"
    if GLOBAL.search(loc) or (re.fullmatch(r"\s*remote\s*", loc, re.I) and HIRE_GLOBALLY.search(text or "")):
        return "ok", "remote, hires globally"
    sp = sponsorship(text)
    if sp == "no":
        return "out", "posting says no visa sponsorship"
    if COUNTRY_REMOTE.search(loc):
        return ("stretch", "country-restricted remote, but posting mentions visa support") if sp == "yes" \
            else ("out", f"remote only within {loc}; needs local work authorization")
    if sp == "yes":
        return "ok", "abroad, posting mentions visa sponsorship"
    return "stretch", "abroad; visa sponsorship not stated"


RANK = {"apply": 0, "adjacent": 1, "stretch": 2, "out": 3}


def verdict(job, text, years=config.YEARS, stretch_gap=config.STRETCH_YEARS):
    """{'verdict', 'family', 'years_asked', 'years_phrase', 'eligibility', 'reasons', 'flags'}."""
    fam = family(job["title"])
    reasons, flags = [], []
    if fam is None:
        return {"verdict": "out", "family": None, "reasons": ["title outside target roles"], "flags": [],
                "years_asked": None, "years_phrase": None, "eligibility": None}
    if job["company"].lower() in config.EXCLUDED_COMPANIES:
        return {"verdict": "out", "family": fam, "reasons": ["current employer"], "flags": [],
                "years_asked": None, "years_phrase": None, "eligibility": None}
    elig, why_loc = eligibility(job.get("location", ""), text)
    reasons.append(why_loc)
    asked, phrase = years_required(text)
    if asked is None:
        yv = "stretch" if SENIOR.search(job["title"]) else "apply"
        reasons.append("years not stated" + (" (senior title)" if yv == "stretch" else ""))
    elif asked <= years:
        yv = "apply"
        reasons.append(f"asks {asked:g}+ years; you have about {years:g}")
        if asked <= 1:
            flags.append("under-levelled: pay may sit below your target")
    elif asked - years <= stretch_gap:
        yv = "stretch"
        reasons.append(f"asks {asked:g}+ years; {asked - years:.1f} short")
    else:
        yv = "out"
        reasons.append(f"asks {asked:g}+ years; {asked - years:.1f} short")
    v = max([{"ok": "apply", "stretch": "stretch", "out": "out"}[elig], yv], key=RANK.get)
    if fam == "qa" and v == "apply":
        v = "adjacent"
    return {"verdict": v, "family": fam, "years_asked": asked, "years_phrase": phrase, "eligibility": elig,
            "reasons": reasons, "flags": flags}


APPLY_MIN_MATCH = 65


def match_gate(verdict, score, missing):
    """A role is only 'apply' when the tailored resume actually covers what the posting asks for."""
    if score is None:
        return verdict, None
    gap = f" (missing: {', '.join(missing[:3])})" if missing else ""
    reason = f"resume match {score}/100{gap}"
    if verdict in ("apply", "adjacent") and score < APPLY_MIN_MATCH:
        return "stretch", f"{reason}: below {APPLY_MIN_MATCH}, the posting wants things you don't show"
    return verdict, reason
