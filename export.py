from __future__ import annotations

import csv
import io
import json

from .models import SearchResult


def to_json(result: SearchResult) -> str:
    return json.dumps(result.model_dump(), indent=2, ensure_ascii=False)


def to_csv(result: SearchResult) -> str:
    if not result.listings:
        return ""
    rows = [l.model_dump() for l in result.listings]
    for r in rows:
        for k, v in r.items():
            if isinstance(v, list):
                r[k] = "; ".join(map(str, v))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
