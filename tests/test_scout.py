from pathlib import Path

import pytest

from scout import hn, yc
from scout.report import CSV_FIELDS, hn_rows, write_csv, yc_rows

FIXTURE = Path(__file__).parent / "fixtures" / "yc_company.html"
COMPANY = {"name": "Example Company", "slug": "example-company", "batch": "Winter 2012",
           "team_size": 9, "all_locations": "London", "one_liner": "Electronics", "website": "https://example.com"}


def test_parse_company_page_extracts_founders_and_eng_roles():
    lead = yc.build_lead(COMPANY, yc.parse_company_page(FIXTURE.read_text()))
    assert [f.name for f in lead.founders] == ["Alex Example"]
    assert [r.title for r in lead.roles] == ["Founding Engineer"]
    assert lead.roles[0].url == "https://www.ycombinator.com/companies/example-company/jobs/founding-engineer"


def test_parse_company_page_rejects_non_yc_html():
    with pytest.raises(ValueError):
        yc.parse_company_page("<html></html>")


@pytest.mark.parametrize("title,expected", [
    ("Founding Engineer", True), ("First Backend Engineer", True), ("Senior Engineer", False),
])
def test_role_is_founding(title, expected):
    role = yc.Role(title, "", "", "", "", "", "")
    assert role.is_founding is expected


def test_hn_comment_with_founding_engineer_becomes_lead():
    item = {"id": 1, "author": "jdoe", "text":
            "Acme | Founding Engineer | REMOTE | $150k<p>We will sponsor visas. Email jobs@acme.dev"}
    lead = hn.parse_comment(item)
    assert lead is not None
    assert lead.company == "Acme"
    assert lead.remote is True
    assert lead.visa == "yes"
    assert "jobs@acme.dev" in lead.emails


def test_hn_comment_without_founding_role_is_ignored():
    assert hn.parse_comment({"id": 2, "author": "x", "text": "BigCo | Senior SRE | Onsite"}) is None


def test_hn_no_visa_wins_over_sponsor_mention():
    item = {"id": 3, "author": "x", "text": "Co | Founding Engineer<p>No visa sponsorship."}
    assert hn.parse_comment(item).visa == "no"


def test_csv_has_one_row_per_founder(tmp_path):
    lead = yc.build_lead(COMPANY, yc.parse_company_page(FIXTURE.read_text()))
    hn_lead = hn.parse_comment({"id": 1, "author": "u", "text": "A | Founding Engineer"})
    rows = yc_rows([lead]) + hn_rows([hn_lead])
    assert len(rows) == len(lead.founders) + 1
    out = tmp_path / "leads.csv"
    write_csv(rows, out)
    assert out.read_text().splitlines()[0] == ",".join(CSV_FIELDS)
