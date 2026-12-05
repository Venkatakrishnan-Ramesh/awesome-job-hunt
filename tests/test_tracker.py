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
