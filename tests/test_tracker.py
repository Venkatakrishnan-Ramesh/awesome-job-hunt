from pathlib import Path

import pytest

from jobhunt.tracker import Application, add, load, stats


def test_add_then_load_roundtrip(tmp_path: Path):
    db = tmp_path / "apps.csv"
    add(db, Application(company="GetCrux", role="Founding Engineer", channel="yc-waas", status="applied"))
    add(db, Application(company="Pond AI", role="Founding Engineer", channel="email", status="applied"))
    apps = load(db)
    assert [a.company for a in apps] == ["GetCrux", "Pond AI"]
    assert apps[0].date, "date should default to today"


def test_unknown_status_is_rejected(tmp_path: Path):
    with pytest.raises(ValueError):
        add(tmp_path / "apps.csv", Application(company="X", role="Y", channel="email", status="maybe"))


def test_duplicate_company_role_is_rejected(tmp_path: Path):
    db = tmp_path / "apps.csv"
    add(db, Application(company="Salus", role="Founding SWE", channel="yc-waas", status="applied"))
    with pytest.raises(ValueError):
        add(db, Application(company="salus", role="Founding SWE", channel="yc-waas", status="applied"))


def test_stats_counts_by_status_and_channel(tmp_path: Path):
    db = tmp_path / "apps.csv"
    add(db, Application(company="A", role="r", channel="email", status="applied"))
    add(db, Application(company="B", role="r", channel="email", status="rejected"))
    add(db, Application(company="C", role="r", channel="linkedin", status="applied"))
    s = stats(load(db))
    assert s["status"] == {"applied": 2, "rejected": 1}
    assert s["channel"] == {"email": 2, "linkedin": 1}


def test_load_missing_file_is_empty(tmp_path: Path):
    assert load(tmp_path / "none.csv") == []


def test_render_html_escapes_and_lists_every_row(tmp_path: Path):
    from jobhunt.tracker import render_html

    apps = [
        Application(company="Acme <script>", role="Founding Eng", channel="email", status="applied", date="2026-12-01"),
        Application(company="Beta", role="SWE", channel="linkedin", status="rejected", date="2026-12-03", link="https://x.test/j"),
    ]
    page = render_html(apps)
    assert "Acme <script>" not in page
    assert "Acme &lt;script&gt;" in page
    assert page.index("Beta") < page.index("Acme"), "newest first"
    assert 'href="https://x.test/j"' in page
    assert ">2<" in page or "2 tracked" in page


def test_cli_add_accepts_explicit_date(tmp_path: Path):
    from jobhunt.tracker import main

    db = tmp_path / "apps.csv"
    assert main(["--db", str(db), "add", "Old Co", "Eng", "--channel", "email", "--date", "2026-11-30"]) == 0
    assert load(db)[0].date == "2026-11-30"


def _apps():
    return [
        Application(company="Old Outreach", role="Eng", channel="linkedin", status="outreach", date="2026-12-01"),
        Application(company="New Outreach", role="Eng", channel="email", status="outreach", date="2026-12-19"),
        Application(company="Acme <b>", role="SWE", channel="email", status="applied", date="2026-12-10", link="https://x.test/j", notes="said <i>hi</i>"),
        Application(company="Nope Inc", role="SWE", channel="ats", status="rejected", date="2026-11-20"),
    ]


def test_kanban_has_a_column_per_status_in_pipeline_order():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    order = [page.index(f'data-col="{s}"') for s in ("drafted", "outreach", "applied", "interview", "offer", "blocked", "rejected", "withdrawn")]
    assert order == sorted(order)


def test_kanban_places_cards_in_their_column_newest_first():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    outreach = page[page.index('data-col="outreach"'):page.index('data-col="applied"')]
    assert "New Outreach" in outreach and "Old Outreach" in outreach
    assert outreach.index("New Outreach") < outreach.index("Old Outreach")
    assert "Acme" not in outreach
    rejected = page[page.index('data-col="rejected"'):]
    assert "Nope Inc" in rejected


def test_kanban_escapes_values_and_links_role():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    assert "Acme <b>" not in page and "said <i>hi</i>" not in page
    assert "Acme &lt;b&gt;" in page
    assert 'href="https://x.test/j"' in page


def test_kanban_flags_stale_outreach_and_applied_only():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    new = page[page.index("New Outreach"):page.index("Old Outreach")]
    assert "follow up" not in new.lower()
    old = page[page.index("Old Outreach"):page.index('data-col="applied"')]
    assert "follow up" in old.lower()
    assert "follow up" not in page[page.index("Nope Inc"):].lower(), "closed cards never ask for follow-up"


def test_kanban_counts_each_column():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    assert 'data-col="outreach"' in page and ">2</span>" in page


def test_cli_kanban_writes_file(tmp_path: Path):
    from jobhunt.tracker import main

    db = tmp_path / "apps.csv"
    add(db, Application(company="Zed", role="SWE", channel="email", status="applied", date="2026-12-01"))
    out = tmp_path / "board.html"
    assert main(["--db", str(db), "kanban", "--out", str(out)]) == 0
    assert "Zed" in out.read_text()


def test_kanban_marks_empty_lanes_so_they_can_shrink():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    lane = lambda s: page[page.index(f'data-col="{s}"') - 40:page.index(f'data-col="{s}"') + 40]
    assert "is-empty" in lane("interview") and "is-empty" in lane("offer")
    assert "is-empty" not in lane("outreach") and "is-empty" not in lane("rejected")


def test_kanban_fits_all_lanes_without_forced_horizontal_scroll():
    from jobhunt.tracker import render_kanban

    page = render_kanban(_apps(), today="2026-12-20")
    assert "flex:0 0 286px" not in page, "fixed-width lanes push Rejected off-screen"
    assert "flex:1 1" in page
