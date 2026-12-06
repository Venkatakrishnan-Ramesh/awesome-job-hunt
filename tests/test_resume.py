from hunt import plugin, resume

JD = """Requirements
- 3+ years of experience in DevOps or SRE
- Hands-on with Kubernetes, CI/CD, Python and GitLab
- Experience with SAST or SCA tooling such as Checkmarx
Preferred
- Terraform and Helm
"""


def test_tailored_resume_adds_nothing_and_respects_groups():
    facts = resume.load_facts()
    for fam in ("devops", "appsec", "security", "ai", "qa"):
        doc = resume.build(facts, JD, fam)
        after = resume.to_markdown(doc)
        truth = plugin.ats().trace(resume.to_markdown(resume.base(facts)), after, plugin.terms())
        assert truth["clean"], (fam, truth)
        groups = [b.get("group") for b in doc["experience"][0]["bullets"] if b.get("group")]
        assert len(groups) == len(set(groups)), "two bullets about the same work stream"


def test_tailoring_puts_posting_relevant_bullets_first():
    doc = resume.build(resume.load_facts(), JD, "devops")
    first = doc["experience"][0]["bullets"][0]["text"]
    assert any(k in first for k in ("Kubernetes", "CI/CD", "GitLab", "Checkmarx"))


def test_every_bullet_is_verbatim_from_facts():
    facts = resume.load_facts()
    allowed = {b["text"] for r in facts["experience"] for b in r["bullets"]}
    doc = resume.build(facts, JD, "security")
    assert all(b["text"] in allowed for r in doc["experience"] for b in r["bullets"])


def test_posting_without_known_skills_still_builds():
    facts = resume.load_facts()
    doc = resume.posting_wording(resume.build(facts, "We value kindness and curiosity.", "devops"), "We value kindness and curiosity.")
    assert doc["experience"]
