"""Streamlit UI: a natural counterparty + exposure -> a cited GO/NO_GO/ABSTAIN pre-assessment.

Decision support, non-determinative: a human decision is always required (AI-Act Art. 14).
Run: uv run --extra ui streamlit run streamlit_app.py
"""

from __future__ import annotations

import streamlit as st

from credit_decision_self_check.app import assess
from credit_decision_self_check.domain.models import Verdict

st.set_page_config(page_title="Credit self-check (#5)", page_icon=None)
st.title("SME credit self-check")
st.caption(
    "AI-generated decision support. Non-determinative: it does not approve credit. "
    "A human analyst decides. Avoid automation bias; read the cited factors."
)

query = st.text_input("Counterparty (SIREN or company name)", value="ACME SAS")
exposure = st.number_input("Requested exposure (EUR, context only)", min_value=0, value=50000)

if st.button("Assess"):
    result = assess(query)
    labels = {
        Verdict.GO: "GO (eligible for human review)",
        Verdict.NO_GO: "NO-GO",
        Verdict.ABSTAIN: "ABSTAIN / refer to a human",
    }
    st.subheader(labels[result.verdict])
    if result.reason:
        st.write(f"Reason: {result.reason}")
    st.write(result.explanation)

    if result.red_flags:
        st.error("Blocking red flags: " + ", ".join(k.value for k in result.red_flags))

    st.markdown("**Cited factors (every factor is sourced):**")
    for factor in result.factors:
        st.write(
            f"- {factor.key.value} = {factor.value} "
            f"({factor.outcome.value}, source: {factor.provenance.source})"
        )

    if result.reflection.rounds:
        st.caption(
            f"Self-critique rounds: {result.reflection.rounds}; "
            f"revised: {result.reflection.revised}"
        )

    st.divider()
    st.markdown("**Human decision (required):**")
    st.radio("Decision", ["approve_review", "decline", "escalate"], horizontal=True)
    st.text_area("Analyst note")
    st.button("Record human decision")
