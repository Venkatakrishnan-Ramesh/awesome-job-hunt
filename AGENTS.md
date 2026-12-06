# Agent rules for awesome-job-hunt

Applies to every coding agent (Claude Code, Codex, others) working in this repo. These rules come from
real incidents during an actual job search; each one exists because something went wrong without it.

## 1. Evidence before claims
- Every claim on a resume, profile, application form or outreach message must trace to `private/facts.json`.
- Run `python3 -m jobhunt.claims <file> --facts private/facts.json` before rendering or sending. Non-zero exit = fix first.
- Scope words are mandatory, not style: "contributed directly", "pilot", "in shadow testing", "validated in SIT".
  A pilot written as production is the fastest way to fail a background check or a founder's first question.
- Never invent numbers. If a metric is missing, leave it out and ask the human for the real figure.

## 2. Outward actions need a human yes
- Drafting is free. Sending a message, submitting an application, posting, connecting, following or
  accepting legal terms/attestations requires explicit approval for that specific action.
- "Apply and let me know" authorizes applications in the agreed batch; it does not authorize
  attestations you have not shown the human, cold messages on new channels, or profile changes.
- Standing approvals on job application sites (no need to ask each time):
  - Tick required privacy-policy / account-creation consent checkboxes.
  - Fetch email one-time login codes from the human's connected inbox and enter them.
    Check spam too; codes can take a minute or two to arrive.
- Still never: type account passwords, solve CAPTCHAs (slider, image, puzzle), or tick
  attestations about eligibility, background or work authorization without showing the human.
  At a CAPTCHA, stop and ask the human to solve it, then continue.

## 2a. Applying to a role (default workflow)
0. Fit gate first: save the JD as text and run
   `python3 -m jobhunt.fit jd.txt --title "<title>" --location "<city, country>" --facts private/facts.json`.
   - GO (exit 0): apply.
   - STRETCH (exit 1): tell the human the reasons; prefer a warm intro (founder, hiring manager) over a cold ATS apply.
   - SKIP (exit 2): do not apply cold. Route to a warm intro or drop it. Apply only if the human overrides
     after seeing the reasons, and log the override in the tracker notes.
   Why: one batch of 8 cold applications (Senior/Lead security roles in Europe, sponsorship needed,
   pen testing/DAST asked) was rejected at the resume screen in 3 to 6 days. Seniority + visa + missing
   hands-on skills is an automatic no; do not spend applications on it.
1. Read the full JD (requirements and responsibilities), not just the LinkedIn summary.
2. Tailor a resume copy for that JD; never edit the master. Reorder sections and reword verified facts toward
   the JD's language. Add nothing that is not in `private/facts.json`; list JD requirements you cannot
   back up as gaps for the human instead.
3. Run the claims check, render, and confirm exactly one page before uploading.
4. Fill the form from facts. Show the human the filled form (or a summary of every answer) before final submit.
5. Record it in the tracker (section 6) and note follow-up dates.

## 3. Platform limits (learned the hard way)
- YC Work at a Startup: 5 applications per week. Queue the rest with their messages in `private/`.
- LinkedIn free tier: personalized invite notes are 200 characters and only a few per month. Spend them on founders who matter.
- LinkedIn "Add skill" dialogs default "Follow this skill" to ON. Untick it or skip.
- Workday: submitted applications cannot be edited. Fix resume-autofill mistakes (company names,
  dates, degree) on the "My Experience" step before continuing. Current employees should apply internally.

## 4. Browser automation hygiene
- One action, then verify. Do not batch a click with the keystrokes that depend on it: if the click fails
  (stale element), the keystrokes still run against whatever has focus.
- Element references can be reused for different elements across snapshots. Resolve to a CSS selector
  or check `:focus` before typing into a field.
- Screenshots can lag behind the DOM. Confirm state from the DOM (value, checked, disabled) before acting.
- The human may be driving the same browser. If the page advances on its own, stop and ask.
- A stale automation Firefox holding the profile lock blocks every launch; ask before killing it.

## 5. Privacy and layout
- `private/` is gitignored: real facts, resumes, trackers, outreach drafts. Never commit it.
- One system for every region. Region is a location filter on the fit gate, not a separate folder or agent.
  - `private/facts.json`: fit profile and claim rules.
  - `private/applications.csv`: the one ledger.
  - `private/shortlists/`: candidate roles.
  - `private/jds/`: saved JDs, also the input to the fit gate.
  - `private/tailored/`: per-JD resumes and letters.
  - `private/visa/`: sponsorship and degree-recognition evidence.
  - `private/archive/`: retired ledgers and agents.
- Worktrees: symlink `private` to the main checkout's `private/` so every session writes to one copy.
- Do not paste personal email, phone or address into public repos, issues or PRs.

## 6. Ledger
- Record every application and outreach in the tracker:
  `python3 -m jobhunt.tracker add "<Company>" "<Role>" --channel <yc-waas|email|linkedin|workday|...> --status applied --link <url>`
