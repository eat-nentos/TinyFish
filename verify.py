"""Stage 6: re-open shortlisted listings and label open / closed / unverified."""
from __future__ import annotations

from .models import Listing
from .tinyfish import Blocked, TinyFishClient, TinyFishError
from .extraction import looks_blocked

CLOSED_PHRASES = ("no longer accepting", "no longer available", "position has been filled",
                  "applications are closed", "applications closed", "job has expired",
                  "this job is closed", "posting has expired", "no longer open")


async def verify(tf: TinyFishClient, l: Listing) -> Listing:
    url = l.apply_url or l.source_url
    try:
        text = await tf.fetch(url, use_cache=False)  # freshness: bypass the session cache
    except TinyFishError as e:
        l.status, l.confidence, l.verification_note = "unverified", 0.2, f"could not re-open: {e}"
        return l
    if not text.strip():
        l.status, l.confidence, l.verification_note = "unverified", 0.2, "empty page on re-open"
    elif looks_blocked(text):
        l.status, l.confidence, l.verification_note = "unverified", 0.2, "login wall/CAPTCHA (not bypassed)"
    elif any(p in text.lower() for p in CLOSED_PHRASES):
        l.status, l.confidence, l.verification_note = "closed", 0.85, "closed wording found on page"
    elif l.role_title != "not stated" and l.role_title.lower()[:20] in text.lower():
        l.status, l.confidence, l.verification_note = "open", 0.8, "page re-opened; role title present, no closed wording"
    else:
        l.status, l.confidence, l.verification_note = "unverified", 0.4, "page loads but role not clearly confirmed"
    return l
