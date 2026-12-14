"""Thin async TinyFish client: Search (free), Fetch (free), Agent (credits).

Economy rules baked in: bounded concurrency, session cache, retry only on
transient failures (429 / 5xx / transport errors), per-call timeouts.

NOTE: Verify the Fetch and Agent *response shapes* against the live docs the first
time you run this (see _extract_text and agent_run). Search/Agent request formats
follow docs.tinyfish.ai.
"""
from __future__ import annotations

import asyncio
import os

import httpx

SEARCH_URL = "https://api.search.tinyfish.ai"
FETCH_URL = "https://api.fetch.tinyfish.ai"
AGENT_URL = "https://agent.tinyfish.ai/v1/automation/run-async"
RUN_URL = "https://agent.tinyfish.ai/v1/runs/{run_id}"

_DONE = {"completed", "succeeded", "success", "done"}
_FAILED = {"failed", "error", "cancelled", "canceled", "timed_out"}


class TinyFishError(Exception):
    pass


class Blocked(TinyFishError):
    """Login wall / CAPTCHA / bot block. Reported, never bypassed."""


def _extract_text(payload) -> str:
    items = payload.get("results") if isinstance(payload, dict) else payload
    if isinstance(items, list) and items and isinstance(items[0], dict):
        for key in ("markdown", "text", "content"):
            if isinstance(items[0].get(key), str):
                return items[0][key]
    if isinstance(payload, dict):
        for key in ("markdown", "text", "content"):
            if isinstance(payload.get(key), str):
                return payload[key]
    return ""


class TinyFishClient:
    def __init__(self, api_key: str | None = None, max_concurrency: int = 4, timeout: float = 45.0):
        key = api_key or os.environ.get("TINYFISH_API_KEY")
        if not key:
            raise TinyFishError("TINYFISH_API_KEY is not set")
        self._http = httpx.AsyncClient(timeout=timeout, headers={"X-API-Key": key})
        self._sem = asyncio.Semaphore(max_concurrency)
        self._cache: dict[tuple, object] = {}
        self.stats = {"search": 0, "fetch": 0, "agent": 0, "cache_hits": 0}

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _request(self, method: str, url: str, **kw) -> dict:
        last = ""
        for attempt in range(3):
            try:
                async with self._sem:
                    r = await self._http.request(method, url, **kw)
            except httpx.TransportError as e:  # transient
                last = str(e)
                await asyncio.sleep(2**attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:  # transient
                last = f"{r.status_code}"
                await asyncio.sleep(2**attempt)
                continue
            if r.status_code >= 400:  # permanent: do not retry
                raise TinyFishError(f"{r.status_code} from {url}: {r.text[:200]}")
            return r.json()
        raise TinyFishError(f"transient failure after retries ({last}): {url}")

    def _cached(self, key: tuple):
        if key in self._cache:
            self.stats["cache_hits"] += 1
            return True, self._cache[key]
        return False, None

    async def search(self, query: str, location: str | None = None) -> list[dict]:
        key = ("search", query, location)
        hit, val = self._cached(key)
        if hit:
            return val  # type: ignore[return-value]
        params = {"query": query}
        if location:
            params["location"] = location
        data = await self._request("GET", SEARCH_URL, params=params)
        self.stats["search"] += 1
        results = data.get("results", [])
        self._cache[key] = results
        return results

    async def fetch(self, url: str, use_cache: bool = True) -> str:
        key = ("fetch", url)
        if use_cache:
            hit, val = self._cached(key)
            if hit:
                return val  # type: ignore[return-value]
        data = await self._request("POST", FETCH_URL, json={"urls": [url]})
        self.stats["fetch"] += 1
        text = _extract_text(data)
        if use_cache:
            self._cache[key] = text
        return text

    async def agent_run(self, url: str, goal: str, timeout_s: float = 120, poll_s: float = 3) -> dict:
        """Credit-consuming. Only for pages that need clicking / pagination / JS."""
        key = ("agent", url, goal)
        hit, val = self._cached(key)
        if hit:
            return val  # type: ignore[return-value]
        start = await self._request("POST", AGENT_URL, json={"url": url, "goal": goal})
        run_id = start.get("run_id")
        if not run_id:
            raise TinyFishError(f"agent did not return run_id: {start}")
        self.stats["agent"] += 1
        deadline = asyncio.get_event_loop().time() + timeout_s
        while asyncio.get_event_loop().time() < deadline:
            run = await self._request("GET", RUN_URL.format(run_id=run_id))
            status = str(run.get("status", "")).lower()
            if status in _DONE:
                self._cache[key] = run
                return run
            if status in _FAILED:
                raise TinyFishError(f"agent run {status}: {run.get('error')}")
            await asyncio.sleep(poll_s)
        raise TinyFishError(f"agent run timed out after {timeout_s}s")
