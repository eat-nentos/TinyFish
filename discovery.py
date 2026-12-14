"""Stage 2: discover candidate links with TinySearch. Snippets are never evidence."""
from __future__ import annotations

from urllib.parse import urlparse

from .models import Candidate, Profile, SourceType
from .tinyfish import TinyFishClient

# Heuristic classifiers for *source type* (not a company list).
ATS_HINTS = ("greenhouse.io", "lever.co", "myworkdayjobs.com", "smartrecruiters.com",
             "ashbyhq.com", "workable.com", "icims.com", "jobvite.com", "recruitee.com")
PLATFORM_HINTS = ("linkedin.com", "internshala.com", "indeed.", "naukri.com", "glassdoor.",
                  "wellfound.com", "unstop.com", "foundit.in", "letsintern.com", "cutshort.io")


def classify(url: str) -> tuple[SourceType, str]:
    domain = urlparse(url).netloc.lower().removeprefix("www.")
    if any(h in domain for h in ATS_HINTS):
        return "employer_ats", domain
    if any(h in domain for h in PLATFORM_HINTS):
        return "job_platform", domain
    return "official_site", domain  # unconfirmed until extraction/verification


def _is_url(s: str) -> bool:
    return s.startswith(("http://", "https://"))


def build_queries(p: Profile) -> tuple[list[str], list[str]]:
    """Returns (discovery_queries, target_queries)."""
    year = p.grad_year or ""
    loc = p.location or ""
    discover: list[str] = []
    roles = p.roles or [f"{p.skills[0]} intern"]
    for role in roles[:3]:
        discover.append(f"{role} internship {loc} {year} apply".strip())
    if p.domains:
        discover.append(f"{p.domains[0]} internship {loc} {p.skills[0]} apply".strip())
    discover.append(f"{' '.join(p.skills[:2])} internship {loc} careers".strip())

    target: list[str] = []
    for c in p.target_companies:
        if not _is_url(c):
            target.append(f"{c} internship careers {loc} {year}".strip())
    return discover, target


async def discover(tf: TinyFishClient, p: Profile, max_candidates: int) -> tuple[list[Candidate], list[dict]]:
    import asyncio

    failures: list[dict] = []
    discover_q, target_q = build_queries(p)
    queries: list[str] = []
    if p.mode in ("discover", "hybrid"):
        queries += discover_q
    if p.mode in ("target", "hybrid"):
        queries += target_q

    results = await asyncio.gather(*(tf.search(q) for q in queries), return_exceptions=True)
    seen: set[str] = set()
    cands: list[Candidate] = []

    # Career URLs the student supplied go in first (they are prioritised).
    if p.mode in ("target", "hybrid"):
        for c in p.target_companies:
            if _is_url(c) and c not in seen:
                st, dom = classify(c)
                seen.add(c)
                cands.append(Candidate(url=c, source_type=st, domain=dom, found_via="user-supplied URL"))

    for q, res in zip(queries, results):
        if isinstance(res, Exception):
            failures.append({"stage": "discovery", "source": q, "reason": str(res)})
            continue
        for r in res:
            url = r.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            st, dom = classify(url)
            cands.append(Candidate(url=url, title=r.get("title", ""), snippet=r.get("snippet", ""),
                                   source_type=st, domain=dom, found_via=q))

    # Prefer authoritative sources when trimming to the credit-friendly cap.
    rank = {"employer_ats": 0, "official_site": 1, "job_platform": 2}
    cands.sort(key=lambda c: rank[c.source_type])
    return cands[:max_candidates], failures
