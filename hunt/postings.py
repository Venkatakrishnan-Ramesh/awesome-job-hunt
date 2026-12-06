"""Full posting text from the companies' public job-board APIs, cached so each posting is fetched once."""
import html
import json
import re
import time
import urllib.request

from . import config, plugin

UA = "hunt personal job search (single user, one request per posting, cached)"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def html_to_text(h):
    h = html.unescape(h or "")
    h = re.sub(r"<(br|/p|/li|/h\d|/div|/ul)[^>]*>", "\n", h, flags=re.I)
    h = re.sub(r"<li[^>]*>", "\n- ", h, flags=re.I)
    h = re.sub(r"<[^>]+>", "", h)
    return re.sub(r"\n\s*\n+", "\n", html.unescape(h)).strip()


_ashby_boards = {}


def _token(job):
    spec = plugin.board_tokens().get(job["company"].lower(), "")
    return spec.split(":", 1)[1] if ":" in spec else ""


def _fetch(job):
    src, url, tok = job.get("source"), job["url"], _token(job)
    if src == "greenhouse":
        num = re.search(r"(\d{6,})", url).group(1)
        d = _get(f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs/{num}?pay_transparency=true")
        pay = [f"{p.get('min_cents', 0) // 100:,}-{p.get('max_cents', 0) // 100:,} {p.get('currency_type', '')} ({p.get('title', '')})"
               for p in d.get("pay_input_ranges") or []]
        return html_to_text(d.get("content")), "; ".join(pay)
    if src == "lever":
        d = _get(f"https://api.lever.co/v0/postings/{tok}/{url.rstrip('/').split('/')[-1]}")
        lists = "\n".join(l.get("text", "") + "\n" + html_to_text(l.get("content")) for l in d.get("lists", []))
        sal = d.get("salaryRange")
        return f"{d.get('descriptionPlain', '')}\n{lists}\n{d.get('additionalPlain') or ''}", \
            (f"{sal['min']:,}-{sal['max']:,} {sal.get('currency', '')}" if sal else "")
    if src == "ashby":
        if tok not in _ashby_boards:
            _ashby_boards[tok] = _get(f"https://api.ashbyhq.com/posting-api/job-board/{tok}?includeCompensation=true")["jobs"]
        uid = url.rstrip("/").split("/")[-1]
        d = next(x for x in _ashby_boards[tok] if x["id"] == uid)
        comp = (d.get("compensation") or {}).get("compensationTierSummary") or ""
        return d.get("descriptionPlain") or html_to_text(d.get("descriptionHtml")), comp
    if src == "workday":
        m = re.match(r"https://([^/]+)/([^/]+)(/job/.+)$", url)
        host, site, path = m.groups()
        tenant = host.split(".")[0]
        d = _get(f"https://{host}/wday/cxs/{tenant}/{site}{path}")
        return html_to_text(d["jobPostingInfo"].get("jobDescription")), ""
    raise ValueError(f"no detail API for source {src!r}")


def get(job, refresh=False):
    """{'text', 'pay', 'status'} for a job record from jobs.py; cached in ~/hunter/postings/<id>.json."""
    config.POSTINGS.mkdir(parents=True, exist_ok=True)
    path = config.POSTINGS / f"{job['id']}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    try:
        text, pay = _fetch(job)
        rec = {"text": text, "pay": pay, "status": "live", "fetched": time.strftime("%Y-%m-%d")}
    except Exception as e:  # recorded, never silently dropped
        rec = {"text": "", "pay": "", "status": f"fetch failed: {e}", "fetched": time.strftime("%Y-%m-%d")}
    path.write_text(json.dumps(rec, ensure_ascii=False))
    time.sleep(config.POLITE_DELAY)
    return rec
