"""One on-demand run: search boards, read postings, decide, tailor resumes, save state (keeping the user's marks)."""
import json
import re
import subprocess
import sys
import time

from . import config, evaluate, postings, resume

KEEP_STATUS = {"applied", "dismissed"}


def _search(log):
    args = [sys.executable, str(config.JOBS_PY), "search", "--all", "--days", str(config.SEARCH_DAYS), "--limit", "2000",
            "--details", "0", "--profile", str(config.PROFILE), "--out", str(config.RAW_JOBS)]
    for name, spec in config.EXTRA_BOARDS.items():
        args += ["--board", f"{name}={spec}"]
    log(f"Searching {len(config.EXTRA_BOARDS)} extra boards plus the bundled ones (about 70 companies)...")
    config.RAW_JOBS.unlink(missing_ok=True)
    p = subprocess.run(args, capture_output=True, text=True, cwd=config.DATA, timeout=1800)
    if not config.RAW_JOBS.exists():
        detail = (p.stderr or p.stdout)[-800:].strip()
        raise RuntimeError(f"jobs.py search wrote no results (exit {p.returncode}): {detail}")
    data = json.loads(config.RAW_JOBS.read_text())
    log(f"Scanned {data.get('scanned', 0):,} postings; {len(data['jobs'])} match your titles.")
    return data["jobs"]


def _gate(r):
    """Re-derive the verdict from the posting rules, then apply the resume-match gate."""
    base = r.get("verdict_rules", r["verdict"])
    r["verdict_rules"] = base
    res = r.get("resume") or {}
    verdict, reason = evaluate.match_gate(base, res.get("score_after"), res.get("missing") or [])
    r["verdict"] = verdict
    r["reasons"] = [x for x in r.get("reasons", []) if not x.startswith("resume match")] + ([reason] if reason else [])


def _dedupe_key(job):
    return job["company"].lower(), re.sub(r"[^a-z0-9]+", " ", job["title"].lower()).strip()


def _load_state():
    return json.loads(config.STATE.read_text()) if config.STATE.exists() else {"jobs": {}}


def save_state(state):
    tmp = config.STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    tmp.replace(config.STATE)


def run(log=print, search=True):
    """search=False re-evaluates the last search from cached postings (after rule or fact changes)."""
    started = time.strftime("%Y-%m-%d %H:%M")
    found = _search(log) if search else json.loads(config.RAW_JOBS.read_text())["jobs"]
    cands = [j for j in found if evaluate.family(j["title"]) and j["company"].lower() not in config.EXCLUDED_COMPANIES
             and not (evaluate.COUNTRY_REMOTE.search(j.get("location", "")) and not evaluate.INDIA.search(j.get("location", "")))]
    log(f"{len(cands)} are in your role families and not locked to another country. Reading postings (cached ones are instant)...")
    results = {}
    for n, job in enumerate(cands, 1):
        post = postings.get(job)
        v = evaluate.verdict(job, post["text"]) if post["text"] else \
            {"verdict": "out", "family": None, "reasons": [post["status"]], "flags": [], "years_asked": None,
             "years_phrase": None, "eligibility": None}
        results[job["id"]] = {**{k: job.get(k) for k in ("id", "company", "title", "location", "url", "posted", "source")},
                              **v, "pay": post.get("pay") or "not disclosed", "fetch": post["status"]}
        if n % 10 == 0:
            log(f"  read {n}/{len(cands)}")
    groups = {}
    for r in results.values():
        groups.setdefault(_dedupe_key(r), []).append(r)
    for rows in groups.values():
        rows.sort(key=lambda r: (evaluate.RANK[r["verdict"]], not evaluate.INDIA.search(r.get("location") or "")))
        for dup in rows[1:]:
            dup["duplicate_of"] = rows[0]["id"]
            rows[0].setdefault("other_locations", []).append(dup["location"])
    live = [r for r in results.values() if r["verdict"] != "out" and not r.get("duplicate_of")]
    log(f"{len(live)} roles worth a look. Tailoring a resume for each...")
    facts = resume.load_facts()
    for r in live:
        jd = (config.POSTINGS / f"{r['id']}.json")
        try:
            r["resume"] = resume.make(r["id"], json.loads(jd.read_text())["text"], r["family"], facts)
        except Exception as e:  # shown on the card, never hidden
            r["resume"] = {"error": str(e)}
        _gate(r)
    state = _load_state()
    old = state["jobs"]
    for jid, r in results.items():
        prev = old.get(jid, {})
        r["first_seen"] = prev.get("first_seen", started)
        r["status"] = prev.get("status") if prev.get("status") in KEEP_STATUS else ("seen" if prev else "new")
        r["status_at"] = prev.get("status_at")
    for jid, prev in old.items():  # roles no longer listed: keep the user's history, mark as closed
        if jid not in results and prev.get("status") in KEEP_STATUS:
            results[jid] = {**prev, "closed": True}
    state = {"last_run": started, "scanned_titles": len(found), "jobs": results}
    save_state(state)
    log(f"Done: {sum(1 for r in live if r['verdict'] == 'apply')} to apply, "
        f"{sum(1 for r in live if r['verdict'] == 'adjacent')} adjacent, {sum(1 for r in live if r['verdict'] == 'stretch')} stretch.")
    return state


def set_status(job_id, status):
    if status not in {"applied", "dismissed", "seen"}:
        raise ValueError(f"unknown status {status!r}")
    state = _load_state()
    if job_id not in state["jobs"]:
        raise KeyError(job_id)
    state["jobs"][job_id].update(status=status, status_at=time.strftime("%Y-%m-%d %H:%M"))
    save_state(state)
    return state["jobs"][job_id]


def rebuild_resumes(log=print):
    """Re-tailor every live role from the current facts.json without searching again."""
    state = _load_state()
    facts = resume.load_facts()
    live = [r for r in state["jobs"].values() if r.get("verdict") != "out" and not r.get("duplicate_of") and not r.get("closed")]
    for n, r in enumerate(live, 1):
        jd = config.POSTINGS / f"{r['id']}.json"
        try:
            r["resume"] = resume.make(r["id"], json.loads(jd.read_text())["text"], r["family"], facts)
        except Exception as e:
            r["resume"] = {"error": str(e)}
        _gate(r)
        if n % 5 == 0:
            log(f"  rebuilt {n}/{len(live)}")
    save_state(state)
    log(f"Rebuilt {len(live)} resumes.")
    return state
