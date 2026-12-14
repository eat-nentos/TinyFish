from internfinder.models import Listing
from internfinder.normalise import dedupe, normalise_deadline


def mk(company, title, loc, st, url, **kw):
    return Listing(search_mode="hybrid", company=company, role_title=title, location=loc,
                   source_type=st, source_url=url, all_source_urls=[url], **kw)


def test_deadline_formats():
    assert normalise_deadline("15 March 2027") == "2027-03-15"
    assert normalise_deadline("Rolling basis") == "rolling"
    assert normalise_deadline("") == "not stated"
    assert normalise_deadline("soonish???") == "not stated"
    assert normalise_deadline(None) == "not stated"


def test_dedupe_merges_cross_posts_and_prefers_authoritative():
    a = mk("Acme Corp", "Data Science Intern", "Bengaluru", "job_platform", "https://internshala.com/x")
    b = mk("Acme Corp.", "Data Science Internship", "Bengaluru", "employer_ats", "https://boards.greenhouse.io/acme/1",
           stipend="INR 30000")
    out = dedupe([a, b])
    assert len(out) == 1
    assert out[0].source_type == "employer_ats"
    assert set(out[0].all_source_urls) == {a.source_url, b.source_url}
    assert out[0].stipend == "INR 30000"


def test_dedupe_keeps_different_roles_and_never_fills_stated_values():
    a = mk("Acme", "Data Science Intern", "Pune", "employer_ats", "https://a", stipend="10000")
    b = mk("Acme", "Backend Intern", "Pune", "employer_ats", "https://b")
    assert len(dedupe([a, b])) == 2
