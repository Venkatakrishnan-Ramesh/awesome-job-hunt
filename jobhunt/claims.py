"""Evidence gate: flag resume/outreach text that makes claims the facts file forbids.

    python -m jobhunt.claims resume.html [more files...] --facts private/facts.json

Two rule types, both read from facts.json["claim_rules"]:
- banned:     regex patterns that must never appear (unverifiable numbers, planned-only work).
- qualifiers: a subject (e.g. "Nightwatch") may only appear on a line that also carries one of its
              required scope words (e.g. "shadow testing"), so a pilot never reads as production.
Exit code 1 if anything is flagged, so it can gate a render or a send.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

BLOCK_TAGS = re.compile(r"</?(li|p|div|br|h[1-6]|tr|ul|ol|section|header)\b[^>]*>", re.I)
ANY_TAG = re.compile(r"<[^>]+>")
STYLE_SCRIPT = re.compile(r"<(style|script)\b.*?</\1>", re.I | re.S)


@dataclass(frozen=True)
class Rules:
    banned: list[dict] = field(default_factory=list)
    qualifiers: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class Finding:
    kind: str  # "banned" | "qualifier"
    line: int
    excerpt: str
    message: str


def html_to_text(raw: str) -> str:
    """Strip markup but keep block boundaries as newlines, so per-line checks stay meaningful."""
    raw = STYLE_SCRIPT.sub("", raw)
    raw = " ".join(raw.split())  # source line wraps inside a bullet are not real boundaries
    raw = BLOCK_TAGS.sub("\n", raw)
    return html.unescape(ANY_TAG.sub("", raw))


def load_rules(facts_path: Path) -> Rules:
    data = json.loads(Path(facts_path).read_text())
    rules = data.get("claim_rules") or {}
    return Rules(banned=list(rules.get("banned", [])), qualifiers=list(rules.get("qualifiers", [])))


def _lines(text: str) -> list[tuple[int, str]]:
    return [(i, " ".join(l.split())) for i, l in enumerate(text.splitlines(), 1) if l.strip()]


def check_text(text: str, rules: Rules) -> list[Finding]:
    findings: list[Finding] = []
    for no, line in _lines(text):
        for rule in rules.banned:
            if re.search(rule["pattern"], line, re.I):
                findings.append(Finding("banned", no, line[:160], f"banned claim: {rule.get('reason', rule['pattern'])}"))
        for rule in rules.qualifiers:
            subject = rule["subject"]
            if re.search(rf"\b{re.escape(subject)}\b", line, re.I) and not any(
                q.lower() in line.lower() for q in rule["must_include"]
            ):
                need = " / ".join(rule["must_include"])
                findings.append(Finding("qualifier", no, line[:160], f"{subject} mentioned without required scope ({need})"))
    return findings


def check_file(path: Path, rules: Rules) -> list[Finding]:
    raw = Path(path).read_text(errors="replace")
    text = html_to_text(raw) if path.suffix.lower() in {".html", ".htm"} else raw
    return check_text(text, rules)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobhunt.claims", description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--facts", type=Path, default=Path("private/facts.json"))
    args = ap.parse_args(argv)
    if not args.facts.exists():
        ap.error(f"facts file not found: {args.facts} (copy facts/facts.example.json to private/)")
    rules = load_rules(args.facts)
    total = 0
    for f in args.files:
        for finding in check_file(f, rules):
            total += 1
            print(f"{f}:{finding.line}: [{finding.kind}] {finding.message}\n    {finding.excerpt}")
    print(f"{total} finding(s)" if total else "clean: no unsupported claims found", file=sys.stderr)
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
