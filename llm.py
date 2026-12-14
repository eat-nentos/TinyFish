from __future__ import annotations

import json
import re

from anthropic import AsyncAnthropic

from .config import MODEL

_client: AsyncAnthropic | None = None


def _get() -> AsyncAnthropic:
    global _client
    if _client is None:
        _client = AsyncAnthropic()  # reads ANTHROPIC_API_KEY
    return _client


def _parse(text: str):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text)


async def ask_json(system: str, user: str, max_tokens: int = 1500):
    last_err: Exception | None = None
    for _ in range(2):
        resp = await _get().messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        try:
            return _parse(text)
        except json.JSONDecodeError as e:
            last_err = e
    raise ValueError(f"LLM did not return valid JSON: {last_err}")
