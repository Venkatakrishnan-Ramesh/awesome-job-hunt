from jobhunt.fit import Profile, assess

ME = Profile(
    years=3.0,
    home_country="India",
    needs_visa_abroad=True,
    gaps=["DAST", "penetration testing", "SIEM", "incident response", "Java"],
)


def test_years_far_above_profile_is_skip():
    jd = "Sr Security Engineer, Vulnerability Management\nIndia\n8+ years of experience in security engineering."
    r = assess("Sr Security Engineer, Vulnerability Management", jd, ME, location="India")
    assert r.verdict == "SKIP"
    assert any("8+" in x for x in r.reasons)


def test_lead_title_is_skip_even_without_years():
    r = assess("Lead Security Engineer", "Own our security program.", ME, location="Amsterdam, Netherlands")
    assert r.verdict == "SKIP"


def test_senior_abroad_without_sponsorship_is_skip():
    jd = "Senior Security Engineer. 5+ years. Must have the right to work in Germany."
    r = assess("Senior Security Engineer", jd, ME, location="Berlin, Germany")
    assert r.verdict == "SKIP"


def test_mid_level_home_country_role_is_go():
    jd = "Security Engineer II. 2+ years with Python, CI/CD and SAST/SCA tooling."
    r = assess("Security Engineer II", jd, ME, location="Bengaluru, India")
    assert r.verdict == "GO", r.reasons


def test_gap_terms_make_it_a_stretch():
    jd = "Security Engineer. 3+ years. Hands-on DAST and penetration testing required."
    r = assess("Security Engineer", jd, ME, location="Bengaluru, India")
    assert r.verdict == "STRETCH"
    assert any("DAST" in x for x in r.reasons)


def test_abroad_with_stated_sponsorship_is_not_penalised_for_visa():
    jd = "Security Engineer. 3+ years. We offer visa sponsorship and relocation support."
    r = assess("Security Engineer", jd, ME, location="Amsterdam, Netherlands")
    assert r.verdict == "GO", r.reasons


def test_abroad_silent_on_visa_is_stretch():
    jd = "Security Engineer. 2+ years of Python."
    r = assess("Security Engineer", jd, ME, location="Dublin, Ireland")
    assert r.verdict == "STRETCH"
    assert any("visa" in x.lower() for x in r.reasons)
