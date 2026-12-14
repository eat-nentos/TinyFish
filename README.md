# Internship Finder (TinyFish x GDG Build Day)

Finds currently open internships for a student profile from live sources, ranks them with
matched/missing skills, verifies the shortlist, and exports CSV/JSON.

## Run
```bash
pip install -r requirements.txt
cp .env.example .env        # add TINYFISH_API_KEY and ANTHROPIC_API_KEY
streamlit run app.py
pytest
```

## Pipeline (one module per stage)
| Stage | Module | What it does |
|---|---|---|
| 1 Input | `models.py` | Typed `Profile`, validation per mode |
| 2 Discovery | `discovery.py` | TinySearch queries built from the profile; classifies source type + domain |
| 3 Extraction | `extraction.py` | TinyFetch first; TinyAgent only if the page returns nothing; LLM extracts fields, "not stated" when missing |
| 4 Normalisation | `normalise.py` | ISO dates, fuzzy cross-source de-dup, keeps every link, prefers authoritative source |
| 5 Ranking | `matching.py` | 0-100 score, matched/missing skills, rationale |
| 6 Verification | `verify.py` | Re-fetches top results (no cache) and labels open / closed / unverified with confidence |
| 7 Output | `app.py`, `export.py` | Filters, provenance, coverage, failed sources, CSV/JSON |

## Modes
Discover (search queries from profile), My target companies (named companies / career URLs),
Hybrid (both, default).

## Safety and economy
- Login walls and CAPTCHAs are reported as failures, never bypassed.
- Nothing is applied for on the user's behalf. No company list or listing is hardcoded.
- Search/Fetch are free; the agent is used only as a fallback. Session cache, bounded
  concurrency, per-source timeout, retry only on transient errors.

## Known limitations (keep README claims honest)
- Job-platform listings are not yet followed through to the employer's own page.
- Verification is heuristic (closed-wording + title presence), hence the confidence value.
- Match scores come from an LLM; they are explanations, not ground truth.
