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
- Never type passwords or 2FA codes. Stop at login walls and ask the human to sign in.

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

## 5. Privacy
- `private/` is gitignored: real facts, resumes, trackers, outreach drafts. Never commit it.
- Do not paste personal email, phone or address into public repos, issues or PRs.

## 6. Ledger
- Record every application and outreach in the tracker:
  `python3 -m jobhunt.tracker add "<Company>" "<Role>" --channel <yc-waas|email|linkedin|workday|...> --status applied --link <url>`
