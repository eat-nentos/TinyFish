import asyncio

import pandas as pd
import streamlit as st

from internfinder.export import to_csv, to_json
from internfinder.models import Profile
from internfinder.pipeline import run_search

st.set_page_config(page_title="Internship Finder", layout="wide")
st.title("Internship Finder")
st.caption("Live search, transparent ranking, verified links. Information is time-stamped: "
           "confirm on the official page before applying.")

MODES = {
    "Hybrid (recommended): broad discovery + my preferred employers": "hybrid",
    "Discover for me: widest coverage, no company list needed": "discover",
    "My target companies: only the employers I name": "target",
}

with st.sidebar:
    st.header("Your profile")
    mode_label = st.radio("Search mode", list(MODES), index=0)
    skills = st.text_input("Skills (comma separated)", "Python, machine learning, SQL")
    roles = st.text_input("Preferred roles", "Data science intern, ML intern")
    c1, c2 = st.columns(2)
    degree = c1.text_input("Degree", "B.Tech CSE")
    grad_year = c2.number_input("Graduation year", 2025, 2032, 2027)
    targets = st.text_area("Target companies or career URLs (one per line)", height=90)
    st.subheader("Preferences (optional)")
    location = st.text_input("Location", "")
    work_mode = st.selectbox("Work mode", ["", "remote", "hybrid", "on-site"])
    min_dur = st.number_input("Min duration (months)", 0, 12, 0)
    min_stipend = st.number_input("Min monthly stipend (INR)", 0, 500000, 0, step=5000)
    domains = st.text_input("Preferred domains", "")
    resume = st.text_area("Resume text (optional)", height=120)
    go = st.button("Find internships", type="primary", use_container_width=True)

if go:
    split = lambda s: [x.strip() for x in s.replace("\n", ",").split(",") if x.strip()]  # noqa: E731
    profile = Profile(
        mode=MODES[mode_label],
        skills=split(skills),
        roles=split(roles),
        degree=degree,
        grad_year=int(grad_year),
        target_companies=[t.strip() for t in targets.splitlines() if t.strip()],
        location=location,
        work_mode=work_mode,
        min_duration_months=min_dur or None,
        min_stipend_inr=min_stipend or None,
        domains=split(domains),
        resume_text=resume,
    )
    with st.status("Running...", expanded=True) as status:
        def progress(stage: str, msg: str):
            st.write(f"**{stage}**: {msg}")
        try:
            st.session_state["result"] = asyncio.run(run_search(profile, progress))
            status.update(label="Done", state="complete")
        except ValueError as e:
            status.update(label=str(e), state="error")

result = st.session_state.get("result")
if result:
    st.markdown(f"Retrieved at **{result.retrieved_at}** (UTC) | "
                f"API usage: {result.api_stats}")
    st.markdown("**Coverage by source type:** " +
                (", ".join(f"{k}: {v}" for k, v in result.coverage.items()) or "none"))

    f1, f2, f3 = st.columns(3)
    min_score = f1.slider("Min match score", 0, 100, 0)
    statuses = f2.multiselect("Status", ["open", "closed", "unverified"], ["open", "unverified"])
    types = f3.multiselect("Source type", ["employer_ats", "official_site", "job_platform"],
                           ["employer_ats", "official_site", "job_platform"])
    shown = [l for l in result.listings
             if l.match_score >= min_score and l.status in statuses and l.source_type in types]

    if not shown:
        st.info("No suitable openings matched these filters. Try widening preferences or switching mode.")
    for l in shown:
        with st.expander(f"{l.match_score}/100 | {l.role_title} at {l.company} | {l.status} "
                         f"({l.confidence:.0%})"):
            st.write(l.match_rationale)
            st.write(f"**Matched:** {', '.join(l.matched_skills) or '-'}  \n"
                     f"**Missing:** {', '.join(l.missing_skills) or '-'}")
            st.write(f"**Location:** {l.location} ({l.work_mode}) | **Duration:** {l.duration} | "
                     f"**Stipend:** {l.stipend} | **Deadline:** {l.deadline}")
            st.write(f"**Eligibility (as written):** {l.eligibility}")
            st.write(f"**Apply:** {l.apply_url}  \n**Preferred source:** {l.preferred_source} "
                     f"({l.source_type})  \n**All links:** {', '.join(l.all_source_urls)}")
            st.caption(f"Verification: {l.verification_note or 'not re-checked (outside top results)'} "
                       f"| retrieved {l.retrieved_at}")

    if result.failures:
        with st.expander(f"{len(result.failures)} sources failed or were blocked (reported, never bypassed)"):
            st.dataframe(pd.DataFrame(result.failures))

    d1, d2 = st.columns(2)
    d1.download_button("Download CSV", to_csv(result), "internships.csv", "text/csv")
    d2.download_button("Download JSON", to_json(result), "internships.json", "application/json")
