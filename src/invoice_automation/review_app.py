"""Streamlit human-in-the-loop review UI for the exception queue.

    python -m invoice_automation.cli review

Shows each rejected document, why it failed, and the extracted values so a
human can fix and approve. This is the deliberate stop before anything is
booked — the system never resolves an exception on its own.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the app runnable via `streamlit run` without any PYTHONPATH juggling.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from invoice_automation.pipeline import load_exceptions  # noqa: E402

st.set_page_config(page_title="Invoice exception queue", layout="wide")
st.title("Invoice exception queue")

rows = load_exceptions()
if not rows:
    st.success("No exceptions. Every document went straight through. ✅")
    st.stop()

st.caption(f"{len(rows)} document(s) need a human decision.")
for r in rows:
    with st.expander(f"⚠️  {r['source_file']}  —  {len(r['issues'])} issue(s)"):
        st.write("**Why it stopped:**")
        for issue in r["issues"]:
            st.markdown(f"- {issue}")
        st.write(f"**Extraction mode:** `{r.get('extraction_mode', 'unknown')}`")
        if r.get("invoice"):
            st.write("**Extracted values:**")
            st.json(r["invoice"])
        c1, c2 = st.columns(2)
        c1.button(
            "Approve as-is",
            key=f"ok-{r['source_file']}",
            disabled=True,
            help="Wire to your ledger to enable — demo build stops here on purpose.",
        )
        c2.button("Reject", key=f"no-{r['source_file']}", disabled=True)
