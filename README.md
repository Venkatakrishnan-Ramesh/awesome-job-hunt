# awesome-job-hunt

A job search toolkit for engineers who use coding agents, built around one rule: **never claim what you can't back up.**

It packages a workflow that ran a real search end to end: finding founders who are hiring, keeping every resume and
outreach claim tied to verified facts, rendering a clean one-page resume, and keeping one ledger of applications.
Agents (Claude Code, Codex) follow [AGENTS.md](AGENTS.md); humans approve anything that leaves the machine.

## What's inside

| Path | What it does |
|---|---|
| `hunt/` | Job search desk: searches ~70 company boards (Greenhouse, Lever, Ashby, Workday), reads each posting, decides Apply / Adjacent / Stretch / Out of reach from years asked, location and visa, and writes a one-page tailored resume per role from verified facts (WeasyPrint). Local dashboard at 127.0.0.1:8765; nothing is submitted for you. Needs the hunter-skill plugin for board lists and ATS scoring. |
| `scout/` | Finds startup founders hiring engineers: YC company pages (founders, LinkedIn/X, roles, pay, visa) and HN "Who is hiring" posts that mention founding engineers. Polite: stdlib only, 1 request/second, disk cache. |
| `jobhunt/claims.py` | Evidence gate. Flags banned claims (unverified numbers, planned-only work) and subjects missing their scope qualifier (a pilot written as production). Exit 1 on findings. |
| `jobhunt/fit.py` | Fit gate run before every application: GO / STRETCH / SKIP from required years, Senior/Lead titles, visa sponsorship and skill gaps in your profile. SKIP means no cold apply. |
| `jobhunt/tracker.py` | CSV ledger of applications and outreach: `add` (with `--date` for backfills), `list`, `stats`, `html` (self-contained filterable page), `kanban` (one lane per status, live search and channel filter, follow-up flag after 7 days). Rejects duplicates and unknown statuses. |
| `resume/` | One-page, single-column, ATS-safe HTML template plus `render.sh`, which runs the claims check, renders with WeasyPrint, and fails unless the PDF is exactly one page with extractable text. |
| `facts/facts.example.json` | Schema for your verified facts and claim rules. Copy to `private/facts.json`. |
| `private/` | Gitignored. Your real facts, resumes, tracker and drafts live here. |

## Quick start

```bash
cp facts/facts.example.json private/facts.json        # fill with YOUR verified facts + claim rules
cp resume/template.html private/resume.html           # write bullets from facts.json
resume/render.sh private/resume.html                  # claims check + 1-page PDF + link list

python3 -m hunt                                       # dashboard (127.0.0.1:8765); `python3 -m hunt run` in terminal
python3 -m scout --max-team 15 --out private/scout    # founders hiring (YC + HN)
python3 -m scout --skip-yc --out private/scout        # HN only, seconds

python3 -m jobhunt.fit jd.txt --title "Security Engineer II" --location "Bengaluru, India"   # GO / STRETCH / SKIP
python3 -m jobhunt.tracker add "Acme" "Founding Engineer" --channel yc-waas --status applied
python3 -m jobhunt.tracker stats
python3 -m jobhunt.tracker html                       # private/tracker.html: filterable table, newest first
python3 -m jobhunt.tracker kanban                     # private/kanban.html: board by status, stale outreach flagged
```

Requirements: Python 3.10+, `uv` (for WeasyPrint without a global install), `poppler` (`pdfinfo`, `pdftotext`).

## Claim rules

`private/facts.json` carries the rules the checker enforces:

```json
"claim_rules": {
  "banned":     [{"pattern": "83\\+\\s*repo", "reason": "count never verified"}],
  "qualifiers": [{"subject": "Nightwatch", "must_include": ["shadow testing"]}]
}
```

A qualifier is checked per line: mentioning the subject is fine only when the same bullet carries the scope word.

## Lessons this repo encodes

- Run the fit gate before applying. Eight cold applications to Senior/Lead roles abroad that needed sponsorship were all rejected at the resume screen within a week.
- Rejections from senior roles you're under-leveled for teach less than founder conversations. Target where your real experience is an asset.
- Founders read links before bullets: put GitHub and your best project at the top.
- Keep employer work and personal projects in separate sections; never present employer IP as your own product.
- Platform limits are real (YC Work at a Startup: 5 applications/week; LinkedIn free invite notes: 200 characters).

## Tests

```bash
uv run --with pytest python -m pytest -q
```

## License

MIT
