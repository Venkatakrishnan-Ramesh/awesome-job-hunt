from pathlib import Path

from jobhunt.claims import Rules, check_text, html_to_text, load_rules

RULES = Rules(
    banned=[{"pattern": r"83\+\s*repo", "reason": "unverifiable count"},
            {"pattern": r"blue[- ]green", "reason": "planned, never delivered"}],
    qualifiers=[{"subject": "Nightwatch", "must_include": ["shadow testing", "shadow mode"]},
                {"subject": "ReleaseBot", "must_include": ["contributed"]}],
)


def test_clean_text_has_no_findings():
    text = "Built Nightwatch, a watchdog now in shadow testing.\nContributed directly to ReleaseBot."
    assert check_text(text, RULES) == []


def test_banned_claim_is_flagged_with_reason():
    findings = check_text("Integrated scans across 83+ repositories.", RULES)
    assert len(findings) == 1
    assert findings[0].kind == "banned"
    assert "unverifiable" in findings[0].message


def test_subject_without_qualifier_is_flagged():
    findings = check_text("Built Nightwatch, a production watchdog for pipelines.", RULES)
    assert [f.kind for f in findings] == ["qualifier"]
    assert "Nightwatch" in findings[0].message


def test_qualifier_check_is_per_line():
    text = "Nightwatch detects failed steps.\nAll agents run in shadow testing."
    kinds = [f.kind for f in check_text(text, RULES)]
    assert kinds == ["qualifier"], "qualifier on another line must not excuse the claim"


def test_html_is_stripped_before_checking():
    html = "<ul><li><b>Nightwatch:</b> built a watchdog</li><li>blue-green deploys</li></ul>"
    text = html_to_text(html)
    assert "<b>" not in text
    kinds = sorted(f.kind for f in check_text(text, RULES))
    assert kinds == ["banned", "qualifier"]


def test_wrapped_html_bullet_is_checked_as_one_line():
    html = "<li><b>Nightwatch:</b> built a Python/Celery watchdog that detects\n      failed steps, now in shadow testing.</li>"
    assert check_text(html_to_text(html), RULES) == []
    html_bad = "<li><b>Nightwatch:</b> built a watchdog that detects\n      failed steps.</li><li>Other work in shadow testing.</li>"
    assert [f.kind for f in check_text(html_to_text(html_bad), RULES)] == ["qualifier"]


def test_load_rules_reads_facts_file(tmp_path: Path):
    facts = tmp_path / "facts.json"
    facts.write_text('{"claim_rules": {"banned": [{"pattern": "30%", "reason": "no basis"}], "qualifiers": []}}')
    rules = load_rules(facts)
    assert check_text("cut effort by 30%", rules)[0].kind == "banned"
