import os
from pathlib import Path

import anthropic
import streamlit as st

# ---------------------------------------------------------------------------
# API key: on Streamlit Cloud it comes from Secrets; locally, extract.py's
# load_dotenv() reads .env. It must be in the environment BEFORE extract is
# imported, because extract.py creates the client at import time.
# ---------------------------------------------------------------------------
try:
    os.environ.setdefault("ANTHROPIC_API_KEY", st.secrets["ANTHROPIC_API_KEY"])
except Exception:
    pass  # local run with no secrets file

from extract import extract  # must come AFTER the key is set

# ---------------------------------------------------------------------------
# Guardrails: the deployed app is public and every extraction is a paid call
# ---------------------------------------------------------------------------
MAX_CHARS = 15_000           # reject huge pastes before they reach the API
MAX_RUNS_PER_SESSION = 5     # per browser tab; the Console spend limit is the real backstop
CACHE_MAX_ENTRIES = 100      # bound the memory the shared cache can use

PASTE_OWN = "Paste your own"

# Human-readable labels for enum values shown on the page
LABELS = {
    "not_stated": "Not stated",
    "hybrid": "Hybrid",
    "remote": "Remote",
    "on_site": "On site",
    "student_visa_ok": "Student visa accepted",
    "full_work_rights": "Full work rights required",
    "citizen_pr_only": "Citizens / PR only",
    "open_to_international": "Open to international candidates",
    "open": "Open",
    "closed": "Closed",
    "expression_of_interest": "Expression of interest",
}


def label(value: str) -> str:
    return LABELS.get(value, value)


@st.cache_data(show_spinner=False, max_entries=CACHE_MAX_ENTRIES)
def run_extraction(ad_text: str):
    """Shared across ALL visitors: the same ad text is only paid for once.
    Exceptions are not cached, so a failed API call can be retried."""
    return extract("web", ad_text)


def show_result(result):
    # 1. Status banner
    if result.status == "ok":
        st.success("Extracted successfully")
    elif result.status == "fallback":
        st.warning("Extracted with a safe fallback: needs review")
    else:
        st.error("Extraction failed: needs review")

    # 2. Metrics side by side
    c1, c2, c3 = st.columns(3)
    c1.metric("Attempts", result.attempts)
    c2.metric("Input tokens", result.input_tokens)
    c3.metric("Output tokens", result.output_tokens)

    # 3. The extracted job
    job = result.job
    if job is not None:
        st.subheader(job.job_title)
        st.write(
            f"**{job.organization}** · {job.location or 'Location not stated'} · "
            f"{label(job.work_mode)}"
        )

        left, right = st.columns(2)
        with left:
            st.markdown("**Required skills**")
            st.write(", ".join(job.required_skills) or "None stated")
        with right:
            st.markdown("**Preferred skills**")
            st.write(", ".join(job.preferred_skills) or "None stated")

        left, right = st.columns(2)
        with left:
            st.markdown("**Required capabilities**")
            st.write(", ".join(job.required_capabilities) or "None stated")
        with right:
            st.markdown("**Preferred capabilities**")
            st.write(", ".join(job.preferred_capabilities) or "None stated")

        st.markdown("**Work rights**")
        st.write(label(job.work_rights))
        if job.work_rights_quote:
            st.markdown(f"> {job.work_rights_quote}")

        st.markdown("**Experience**")
        st.write(job.experience_requirement or "Not stated")
        if job.graduation_requirement:
            st.markdown("**Graduation requirement**")
            st.write(job.graduation_requirement)

        d1, d2, d3 = st.columns(3)
        with d1:
            st.markdown("**Closing date**")
            st.write(job.closing_date.isoformat() if job.closing_date else "Not stated")
        with d2:
            st.markdown("**Start date**")
            st.write(job.start_date_text or "Not stated")
        with d3:
            st.markdown("**Application status**")
            st.write(label(job.application_status))

    # 4. Details for the curious
    with st.expander("Errors and raw JSON"):
        for error in result.errors:
            st.code(error)
        st.json(result.model_dump(mode="json"))

    st.download_button(
        "Download JSON",
        result.model_dump_json(indent=2),
        file_name="extraction.json",
        mime="application/json",
    )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Job Ad Analyser", page_icon="📄")
st.title("Job Ad Analyser")
st.write("Paste a job ad and get its key details as structured data.")

# Fail early with a clear message if the key is missing (e.g. Secrets not set on deploy).
# Without this, the first click crashes with a confusing authentication TypeError.
if not os.environ.get("ANTHROPIC_API_KEY"):
    st.error("The app is not configured: ANTHROPIC_API_KEY is missing.")
    st.stop()

SAMPLES = {p.stem: p for p in sorted(Path("data/ads").glob("*.txt"))}
choice = st.selectbox("Try a sample ad, or paste your own", [PASTE_OWN] + list(SAMPLES))
default_text = "" if choice == PASTE_OWN else SAMPLES[choice].read_text(encoding="utf-8")
ad_text = st.text_area("Job ad", value=default_text, height=300, key=f"ad_{choice}")

clicked = st.button("Extract")

if clicked:
    runs_used = st.session_state.get("runs", 0)
    if not ad_text.strip():
        st.warning("Paste an ad or pick a sample first.")
    elif len(ad_text) > MAX_CHARS:
        st.error(f"That ad is too long ({len(ad_text):,} characters). The limit is {MAX_CHARS:,}.")
    elif runs_used >= MAX_RUNS_PER_SESSION:
        st.error("You've reached the demo limit for this session.")
    else:
        st.session_state["runs"] = runs_used + 1
        try:
            with st.spinner("Extracting..."):
                st.session_state["result"] = run_extraction(ad_text)
                st.session_state["result_text"] = ad_text
        except anthropic.APIError:
            # Covers connection errors, rate limits after the SDK's own retries, auth and server errors.
            # The details go to the server logs, never to the page.
            st.error("The model service is unavailable right now. Please try again in a minute.")

# Drawn AFTER the click is handled, so it already shows this click's count
st.caption(
    f"Demo limit: {st.session_state.get('runs', 0)}/{MAX_RUNS_PER_SESSION} "
    "extractions used this session."
)

if "result" in st.session_state:
    if st.session_state.get("result_text") != ad_text:
        st.info("This result is for a previous ad. Click **Extract** to analyse the one above.")
    show_result(st.session_state["result"])
