"""Tailored resumes from the verified fact base: select and reorder only, then prove it with ats.trace."""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import config, plugin

FAMILY_SUMMARY = {"devops": "platform", "appsec": "appsec", "security": "appsec", "ai": "ai", "qa": "qa"}
MAX_MAIN_BULLETS = 6
# Bullets that define each role type get a head start; posting relevance decides the rest.
FAMILY_PRIORITY = {
    "devops": {"refreshradar": 9, "ciscan": 7, "sonar_dash": 6, "spanner_ansible": 6, "masking": 5, "sfconfig": 4, "pipelines": 4, "release": 3, "k8s": 3},
    "appsec": {"ciscan": 14, "gates": 9, "sonar_dash": 7, "masking": 7, "iam": 6, "spanner_ansible": 5, "governance80": 4, "pipelines": 3},
    "security": {"ciscan": 10, "masking": 7, "sonar_dash": 6, "spanner_ansible": 5, "gates": 5, "iam": 5, "refreshradar": 3},
    "ai": {"athena_gke": 14, "mask_agent": 10, "agentrak": 9, "ciscan": 6, "refreshradar": 4},
    "qa": {"sonar_dash": 9, "ciscan": 8, "gates": 6, "refreshradar": 4, "pipelines": 4},
}
PROJECTS_BY_FAMILY = {
    "appsec": ["attack_engine", "memory_anchor"], "security": ["attack_engine", "memory_anchor"],
    "devops": ["attack_engine"], "qa": ["attack_engine"], "ai": ["attack_engine", "operationalml"],
}
FONTS = Path(__file__).with_name("fonts")


def load_facts():
    return json.loads(config.FACTS.read_text())


def _jd_terms(jd_text):
    ats, terms = plugin.ats(), plugin.terms()
    return {s[2] for s in ats.find_spans(ats.norm_text(jd_text), terms)}


def _words(text):
    return {w for w in re.findall(r"[a-z][a-z+#/.-]{2,}", text.lower()) if w not in _STOP}


_STOP = set("and the with for from into across using that this our your are was were have has will build built team".split())


def relevance(text, jd_terms, jd_words):
    ats, terms = plugin.ats(), plugin.terms()
    hits = {s[2] for s in ats.find_spans(ats.norm_text(text), terms)} & jd_terms
    return 3 * len(hits) + len(_words(text) & jd_words) * 0.25


def _pick_bullets(bullets, jd_terms, jd_words, limit, family=None):
    boost = FAMILY_PRIORITY.get(family, {})
    scored = sorted(bullets, key=lambda b: -(relevance(b["text"], jd_terms, jd_words) + boost.get(b["id"], 0)))
    chosen, groups = [], set()
    for b in scored:
        g = b.get("group")
        if g and g in groups:
            continue
        chosen.append(b)
        if g:
            groups.add(g)
        if len(chosen) == limit:
            break
    return chosen


def build(facts, jd_text, family):
    """Structured resume tailored to one posting (no new facts, only selection and order)."""
    jd_terms, jd_words = _jd_terms(jd_text), _words(jd_text)
    exp = []
    for i, role in enumerate(facts["experience"]):
        if role.get("optional"):
            if family != "ai":  # research and consulting roles only strengthen AI applications
                continue
        limit = MAX_MAIN_BULLETS if i == 0 else 1
        exp.append({**role, "bullets": _pick_bullets(role["bullets"], jd_terms, jd_words, limit, family)})
    skills = []
    for cat, items in facts["skills"].items():
        ranked = sorted(items, key=lambda s: -relevance(s, jd_terms, jd_words))
        skills.append((cat, ranked, sum(relevance(s, jd_terms, jd_words) for s in items)))
    skills.sort(key=lambda c: -c[2])
    by_id = {p["id"]: p for p in facts["projects"]}
    projects = [by_id[i] for i in PROJECTS_BY_FAMILY.get(family, ["attack_engine"]) if i in by_id]
    pubs = facts["publications"][: 3 if family == "ai" else 1]
    return {"contact": facts["contact"], "summary": facts["summaries"][FAMILY_SUMMARY.get(family, "platform")], "experience": exp,
            "skills": [(c, items) for c, items, _ in skills], "projects": projects, "education": facts["education"],
            "publications": pubs, "honors": facts.get("honors", []) if family == "ai" else []}


def base(facts):
    """Everything verified, default order: the 'before' for scoring and the source for the truth check."""
    return {"contact": facts["contact"], "summary": " ".join(facts["summaries"].values()),
            "experience": facts["experience"], "skills": list(facts["skills"].items()), "projects": facts["projects"],
            "education": facts["education"], "publications": facts["publications"], "honors": facts.get("honors", [])}


def to_markdown(doc):
    c = doc["contact"]
    lines = [c["name"], f"{c['location']} · {c['email']} · {c['phone']}", " · ".join(c["links"].values()), "",
             "Summary", doc["summary"], "", "Experience"]
    for r in doc["experience"]:
        place = f", {r['place']}" if r.get("place") else ""
        lines.append(f"{r['title']}, {r['company']}{place}, {r['dates']}")
        lines += [f"- {b['text']}" for b in r["bullets"]]
        lines.append("")
    if doc["projects"]:
        lines.append("Projects")
        lines += [f"- {p['name']} ({p['stack']}): {p['text']}" for p in doc["projects"]]
        lines.append("")
    lines.append("Education")
    lines += [f"{e['school']}, {e['degree']}, {e['dates']}" for e in doc["education"]]
    lines += ["", "Skills"] + [f"{cat}: {', '.join(items)}" for cat, items in doc["skills"]]
    if doc["publications"]:
        lines += ["", "Publications"] + [f"- {p}" for p in doc["publications"]]
    if doc["honors"]:
        lines += ["", "Honors"] + [f"- {h}" for h in doc["honors"]]
    return "\n".join(lines).strip() + "\n"


def _face(style, weight, file):
    return (f"@font-face{{font-family:'Tinos';font-style:{style};font-weight:{weight};"
            f"src:url('{(FONTS / file).as_uri()}') format('truetype')}}")


CSS = "".join([_face("normal", 400, "Tinos-Regular.ttf"), _face("normal", 700, "Tinos-Bold.ttf"),
               _face("italic", 400, "Tinos-Italic.ttf"), _face("italic", 700, "Tinos-BoldItalic.ttf")]) + """
@page{size:A4;margin:12mm 15mm}
body{font:10.4pt/1.28 'Tinos','Times New Roman',serif;color:#000;margin:0}
h1{font-size:16pt;font-weight:700;text-align:center;margin:0;letter-spacing:.02em}
.contact{text-align:center;font-size:9.6pt;margin:2pt 0 4pt}
.contact a{color:#000;text-decoration:none}
h2{font-size:10.6pt;font-weight:700;text-transform:uppercase;letter-spacing:.08em;border-bottom:.8pt solid #000;
   margin:8pt 0 3pt;padding-bottom:1pt}
.row{display:flex;justify-content:space-between;gap:10pt}
.row>span:last-child{white-space:nowrap;text-align:right}
.org{font-weight:700;margin-top:4pt}.pos{font-style:italic}
ul{margin:1pt 0 0;padding:0;list-style:none}li{margin:.8pt 0;padding-left:11pt;text-indent:-8pt}
p{margin:0}.sum{text-align:justify}.sk b{font-weight:700}"""


def _split_place(school):
    name, _, place = school.rpartition(", ")
    return (name, place) if name else (school, "")


def to_html(doc):
    """Harvard-style, single column, standard headings: reads cleanly in applicant tracking systems."""
    e = html.escape
    c = doc["contact"]
    links = " | ".join(f'<a href="{e(u)}">{e(u.replace("https://", "").replace("www.", "").rstrip("/"))}</a>'
                       for u in c["links"].values())
    out = [f"<!doctype html><html><head><meta charset='utf-8'><title>{e(c['name'])} - Resume</title><style>{CSS}</style></head><body>",
           f"<h1>{e(c['name'])}</h1><p class='contact'>{e(c['location'])} | {e(c['email'])} | {e(c['phone'])}<br>{links}</p>",
           f"<h2>Summary</h2><p class='sum'>{e(doc['summary'])}</p><h2>Experience</h2>"]
    prev = None
    for r in doc["experience"]:
        if r["company"] != prev:
            place = (r.get("place") or "") + (", India" if r.get("place") == "Bengaluru" else "")
            out.append(f"<div class='row org'><span>{e(r['company'])}</span><span>{e(place)}</span></div>")
            prev = r["company"]
        out.append(f"<div class='row pos'><span>{e(r['title'])}</span><span>{e(r['dates'])}</span></div><ul>")
        out += [f"<li>\u2022 {e(b['text'])}</li>" for b in r["bullets"]]
        out.append("</ul>")
    if doc["projects"]:
        out.append("<h2>Projects</h2>")
        for p in doc["projects"]:
            out.append(f"<div class='row org'><span>{e(p['name'])}</span><span class='pos'>{e(p['stack'])}</span></div>"
                       f"<ul><li>\u2022 {e(p['text'])}</li></ul>")
    out.append("<h2>Education</h2>")
    for x in doc["education"]:
        name, place = _split_place(x["school"])
        out.append(f"<div class='row org'><span>{e(name)}</span><span>{e(place)}</span></div>"
                   f"<div class='row pos'><span>{e(x['degree'])}</span><span>{e(x['dates'])}</span></div>")
    out.append("<h2>Technical Skills</h2>" + "".join(f"<p class='sk'><b>{e(cat)}:</b> {e(', '.join(items))}</p>" for cat, items in doc["skills"]))
    if doc["publications"]:
        out.append("<h2>Publications</h2><ul>" + "".join(f"<li>\u2022 {e(p)}</li>" for p in doc["publications"]) + "</ul>")
    if doc["honors"]:
        out.append("<h2>Honors</h2><ul>" + "".join(f"<li>\u2022 {e(h)}</li>" for h in doc["honors"]) + "</ul>")
    return "".join(out) + "</body></html>"


BULLET_CHARS = ("•", "-", "*", "·")


def pdf_text(pdf_path):
    """What an applicant tracking system extracts from the PDF, with wrapped bullet lines re-joined as ATS parsers do."""
    raw = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=True).stdout
    lines, merged = [l.rstrip() for l in raw.splitlines()], []
    for line in lines:
        cont = merged and merged[-1].lstrip().startswith(BULLET_CHARS) and line.strip() \
            and not line.lstrip().startswith(BULLET_CHARS) and not line.isupper()
        if cont:
            merged[-1] = merged[-1] + " " + line.strip()
        else:
            merged.append(line)
    return "\n".join(merged)


def to_pdf(html_path, pdf_path):
    """Render with WeasyPrint (no Chromium): the installed binary if present, else via uv."""
    exe = shutil.which("weasyprint")
    cmd = [exe] if exe else ["uv", "run", "-q", "--with", "weasyprint", "weasyprint"]
    subprocess.run([*cmd, str(html_path), str(pdf_path)], check=True, capture_output=True, timeout=180)


def pdf_pages(pdf_path):
    out = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))


def shrink(doc):
    """Drop the lowest-value content first; returns False when nothing is left to drop."""
    if doc["honors"]:
        doc["honors"] = []
    elif doc["publications"]:
        doc["publications"] = doc["publications"][:-1]
    elif len(doc["projects"]) > 1:
        doc["projects"] = doc["projects"][:-1]
    elif any(r.get("optional") for r in doc["experience"]):
        doc["experience"] = [r for r in doc["experience"] if not r.get("optional")][:] + \
            [r for r in doc["experience"] if r.get("optional")][:-1]
    elif len(doc["experience"][0]["bullets"]) > 4:
        doc["experience"][0] = {**doc["experience"][0], "bullets": doc["experience"][0]["bullets"][:-1]}
    else:
        return False
    return True


def current_cv_text():
    """Text of the CV the user would otherwise send (profile resume_path), cached as base_cv.txt."""
    cache = config.RESUMES / "base_cv.txt"
    if not cache.exists():
        src = json.loads(config.PROFILE.read_text()).get("resume_path", "")
        txt = subprocess.run(["pdftotext", "-layout", src, "-"], capture_output=True, text=True, check=True).stdout if src.endswith(".pdf") else Path(src).read_text()
        cache.write_text(txt)
    return cache.read_text()


def posting_wording(doc, jd_text):
    """Where you have a skill the posting names differently ("Google Cloud" vs "Google Cloud Platform"),
    also show the posting's own words next to yours. Same skill, so the truth check stays clean."""
    ats, terms = plugin.ats(), plugin.terms()
    try:
        res = ats.score(to_markdown(doc), jd_text, terms)
    except ats.AtsError:  # posting names no known skills: nothing to align
        return doc
    skills = [(cat, list(items)) for cat, items in doc["skills"]]
    for rw in res.get("reword", []):
        mine, theirs = rw["you_wrote"].lower(), rw["posting_says"]
        for cat, items in skills:
            hit = next((i for i, x in enumerate(items) if x.lower() == mine), None)
            if hit is not None and theirs.lower() not in items[hit].lower():
                items[hit] = f"{items[hit]} ({theirs})"
                break
    return {**doc, "skills": skills}


def make(job_id, jd_text, family, facts=None):
    """Write <id>.md/.html/.pdf and the job description; return score before/after and the truth check."""
    facts = facts or load_facts()
    ats, terms = plugin.ats(), plugin.terms()
    before_md = to_markdown(base(facts))
    doc = posting_wording(build(facts, jd_text, family), jd_text)
    config.OUT_RESUMES.mkdir(parents=True, exist_ok=True)
    stem = config.OUT_RESUMES / job_id
    (config.RESUMES / "base.md").write_text(before_md)
    Path(f"{stem}.jd.md").write_text(jd_text)
    html_path, pdf_path, stamp = Path(f"{stem}.html"), Path(f"{stem}.pdf"), Path(f"{stem}.sha")
    digest = hashlib.sha1((to_html(doc) + "v8").encode()).hexdigest()[:12]
    if not (pdf_path.exists() and stamp.exists() and stamp.read_text().startswith(digest)):
        while True:
            html_path.write_text(to_html(doc))
            to_pdf(html_path, pdf_path)
            if pdf_pages(pdf_path) <= 1 or not shrink(doc):
                break
        Path(f"{stem}.doc.json").write_text(json.dumps(doc, ensure_ascii=False))
        stamp.write_text(digest)
    else:
        doc = json.loads(Path(f"{stem}.doc.json").read_text())
    after_md = to_markdown(doc)
    truth = ats.trace(before_md, after_md, terms)
    if not truth["clean"]:
        pdf_path.unlink(missing_ok=True)
        raise RuntimeError(f"truth check failed for {job_id}: {truth}")  # never ship an invented claim
    Path(f"{stem}.md").write_text(after_md)
    out = {"pdf": str(pdf_path), "truth": "clean"}
    try:
        b, a = ats.score(current_cv_text(), jd_text, terms), ats.score(pdf_text(pdf_path), jd_text, terms)
        matched = sorted({t["term"] for row in a["must"] + a["preferred"] for g in row["groups"] for t in g["terms"] if t["status"] == "yes"})
        out.update(score_before=b["score"], score_after=a["score"], matched=matched[:14],
                   missing=[m["term"] for m in a["missing"]][:10], reword=[r["term"] for r in a["reword"]][:10])
    except ats.AtsError:
        out.update(score_before=None, score_after=None, missing=[], reword=[], matched=[])
    return out
