"""Stage 4: canonical dates and cross-source de-duplication."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from dateutil import parser as dateparser

from .models import NOT_STATED, Listing

_SOURCE_RANK = {"employer_ats": 0, "official_site": 1, "job_platform": 2}


def normalise_deadline(raw) -> str:
    if raw is None:
        return NOT_STATED
    s = str(raw).strip()
    low = s.lower()
    if low in {"", "not stated", "n/a", "na", "none", "null", "-"}:
        return NOT_STATED
    if any(w in low for w in ("rolling", "until filled", "asap", "ongoing")):
        return "rolling"
    try:
        return dateparser.parse(s, dayfirst=True).date().isoformat()
    except (ValueError, OverflowError):
        return NOT_STATED


def _clean(s: str) -> str:
    s = s.lower()
    s = re.sub(r"\b(intern(ship)?|summer|winter|trainee|20\d\d|program(me)?)\b", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def _same(a: Listing, b: Listing) -> bool:
    if _sim(_clean(a.company), _clean(b.company)) < 0.9:
        return False
    if _sim(_clean(a.role_title), _clean(b.role_title)) < 0.85:
        return False
    la, lb = a.location.lower(), b.location.lower()
    if NOT_STATED in (la, lb):
        return True
    return _sim(la, lb) > 0.7 or la in lb or lb in la


def merge_group(group: list[Listing]) -> Listing:
    group = sorted(group, key=lambda l: _SOURCE_RANK[l.source_type])
    best = group[0].model_copy(deep=True)
    urls: list[str] = []
    for l in group:
        for u in l.all_source_urls + [l.source_url]:
            if u and u not in urls:
                urls.append(u)
    best.all_source_urls = urls
    best.preferred_source = best.source_url  # most authoritative source seen
    # fill gaps from the other copies (never overwrite stated values)
    for l in group[1:]:
        for f in ("duration", "stipend", "eligibility", "deadline", "location", "work_mode"):
            if getattr(best, f) == NOT_STATED and getattr(l, f) != NOT_STATED:
                setattr(best, f, getattr(l, f))
        if not best.skills_required and l.skills_required:
            best.skills_required = l.skills_required
    return best


def dedupe(listings: list[Listing]) -> list[Listing]:
    groups: list[list[Listing]] = []
    for l in listings:
        for g in groups:
            if _same(g[0], l):
                g.append(l)
                break
        else:
            groups.append([l])
    return [merge_group(g) for g in groups]
