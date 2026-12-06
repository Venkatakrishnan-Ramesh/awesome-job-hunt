from hunt import evaluate as ev


def job(title, location="Bengaluru, India", company="Acme"):
    return {"title": title, "location": location, "company": company}


def test_family_classifies_targets_and_drops_noise():
    assert ev.family("Senior DevOps Engineer") == "devops"
    assert ev.family("Security Engineer - Cloud & Infrastructure Security") == "security"
    assert ev.family("Software Engineer (AI with Gen AI)") == "ai"
    assert ev.family("Software Development Engineer in Test, SASE") == "qa"
    assert ev.family("Senior Solutions Engineer") is None
    assert ev.family("Welding Automation Engineer") is None
    assert ev.family("Staff Platform Engineer") is None


def test_years_required_reads_requirements_not_company_history():
    text = "For more than 25 years, NVIDIA has been transforming graphics.\n- 8+ years of hands-on experience in DevOps"
    assert ev.years_required(text)[0] == 8
    assert ev.years_required("- 6 months - 1 year of total work experience")[0] == 0.5
    assert ev.years_required("Experience: 5-7 years of hands-on experience in product security")[0] == 5
    assert ev.years_required("You have 3+ years of experience in Security Engineering")[0] == 3
    assert ev.years_required("We value curiosity.")[0] is None


def test_years_required_takes_the_largest_minimum():
    text = "- 8+ years of software engineering experience\n- 2+ years in a senior capacity owning designs"
    assert ev.years_required(text)[0] == 8


def test_eligibility_india_global_and_abroad():
    assert ev.eligibility("India (Remote)", "")[0] == "ok"
    assert ev.eligibility("Remote, Global", "")[0] == "ok"
    assert ev.eligibility("Remote", "We hire globally.")[0] == "ok"
    assert ev.eligibility("Remote - US", "")[0] == "out"
    assert ev.eligibility("Dublin, Ireland", "")[0] == "stretch"
    assert ev.eligibility("London, UK", "Visa sponsorship is available for this role.")[0] == "ok"
    assert ev.eligibility("San Francisco", "We are unable to sponsor visas.")[0] == "out"


def test_verdict_combines_years_and_location():
    assert ev.verdict(job("Security Engineer"), "You have 3+ years of experience in DevOps")["verdict"] == "stretch"
    assert ev.verdict(job("DevOps Engineer"), "2+ years of experience with CI/CD")["verdict"] == "apply"
    assert ev.verdict(job("Senior DevOps Engineer"), "8+ years of hands-on experience")["verdict"] == "out"
    assert ev.verdict(job("Senior Software Engineer - SRE"), "Deep Kubernetes expertise")["verdict"] == "stretch"
    assert ev.verdict(job("SDET", "Pune, India"), "2 years of experience in testing")["verdict"] == "adjacent"
    assert ev.verdict(job("Platform Engineer", "Remote - US"), "")["verdict"] == "out"


def test_verdict_flags_under_levelled_and_skips_current_employer():
    r = ev.verdict(job("Infrastructure Engineer"), "- 6 months - 1 year of total work experience")
    assert r["verdict"] == "apply" and r["flags"]
    assert ev.verdict(job("DevOps Engineer", company="Current Employer Inc"), "")["verdict"] == "out"


def test_us_person_and_country_remote_roles_are_out():
    assert ev.eligibility("Bastrop, TX", "To conform to U.S. Government export control regulations (ITAR), applicant must be a U.S. person")[0] == "out"
    assert ev.eligibility("US Remote", "")[0] == "out"


def test_device_it_admin_roles_are_not_platform_engineering():
    assert ev.family("IT Systems Engineer, Client Platform Engineer, ChromeOS") is None


def test_product_security_titles_get_their_own_family():
    assert ev.family("Product Security Engineer") == "appsec"
    assert ev.family("Senior Application Security Engineer") == "appsec"
    assert ev.family("Security Engineer - Detection and Response") == "security"


def test_match_gate_downgrades_weak_matches_only():
    assert ev.match_gate("apply", 55, ["statistics"])[0] == "stretch"
    assert ev.match_gate("apply", 82, [])[0] == "apply"
    assert ev.match_gate("stretch", 90, [])[0] == "stretch"
    assert ev.match_gate("apply", None, [])[0] == "apply"
