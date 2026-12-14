"""Orchestrator. One failed source never stops the search (FR-1.4)."""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timezone
from typing import Callable

from . import config
from .discovery import discover
from .extraction import extract
from .matching import score
from .models import Listing, Profile, SearchResult
from .normalise import dedupe
from .tinyfish import TinyFishClient
from .verify import verify

Progress = Callable[[str, str], None]


async def _bounded(coro, timeout: float):
    return await asyncio.wait_for(coro, timeout=timeout)


async def run_search(profile: Profile, on_progress: Progress | None = None) -> SearchResult:
    note = on_progress or (lambda stage, msg: None)
    profile.validate_for_mode()
    tf = TinyFishClient(max_concurrency=config.MAX_CONCURRENCY)
    failures: list[dict] = []
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        note("discovery", f"Searching live sources in '{profile.mode}' mode...")
        cands, f = await discover(tf, profile, config.MAX_CANDIDATES)
        failures += f
        note("discovery", f"{len(cands)} candidate links found")

        note("extraction", "Reading postings...")

        async def one(c):
            try:
                return await _bounded(extract(tf, c, profile), config.SOURCE_TIMEOUT_S)
            except Exception as e:  # noqa: BLE001 - isolate every source
                failures.append({"stage": "extraction", "source": c.url, "domain": c.domain,
                                 "reason": f"{type(e).__name__}: {e}"})
                return None

        extracted = [l for l in await asyncio.gather(*(one(c) for c in cands)) if l]
        note("extraction", f"{len(extracted)} internship postings extracted")

        listings = dedupe(extracted)
        note("normalisation", f"{len(listings)} unique listings after de-duplication")

        open_candidates = [l for l in listings if l.status != "closed"]
        note("matching", f"Scoring {len(open_candidates)} listings against the profile...")

        async def match(l: Listing):
            try:
                return await _bounded(score(l, profile), config.SOURCE_TIMEOUT_S)
            except Exception as e:  # noqa: BLE001
                failures.append({"stage": "matching", "source": l.source_url, "reason": str(e)})
                return None

        scored = [l for l in await asyncio.gather(*(match(l) for l in open_candidates)) if l]
        scored.sort(key=lambda l: l.match_score, reverse=True)

        top = scored[: config.VERIFY_TOP_N]
        note("verification", f"Re-opening top {len(top)} links to confirm they are live...")
        await asyncio.gather(*(verify(tf, l) for l in top), return_exceptions=True)

        coverage = dict(Counter(l.source_type for l in scored))
        return SearchResult(
            listings=scored,
            coverage=coverage,
            failures=failures,
            api_stats=tf.stats,
            retrieved_at=started,
        )
    finally:
        await tf.aclose()
