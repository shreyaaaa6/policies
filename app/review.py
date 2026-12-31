"""Local Streamlit review dashboard for Ripple findings."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import streamlit as st

from ripple.audit import run_full_audit
from ripple.patch import attach_proposed_edits
from ripple.review import (
    apply_approved_edits,
    deduplicate_findings,
    escape_markdown_dollars,
    format_diff,
    load_findings,
    record_decision,
    save_findings,
)

FINDINGS_PATH = Path("findings.json")
AUDIT_PATH = Path("audit_log.jsonl")
DOCS_ROOT = Path("data/docs")

st.set_page_config(page_title="Ripple Review", layout="wide")
st.title("Ripple — Policy Drift Review")
st.caption("Local human-in-the-loop review for downstream documentation updates.")

with st.sidebar:
    st.header("Audit Controls")
    reviewer = st.text_input("Reviewer", value="shreya")
    if st.button("Run Full Audit & Draft Patches"):
        findings = run_full_audit(docs_root=DOCS_ROOT)
        findings = deduplicate_findings(attach_proposed_edits(findings, docs_root=DOCS_ROOT))
        save_findings(findings, FINDINGS_PATH)
        st.success(f"Audited {len(findings)} finding(s).")
        st.rerun()

    if st.button("Apply Approved Edits"):
        updated = apply_approved_edits(
            reviewer=reviewer,
            docs_root=DOCS_ROOT,
            findings_path=FINDINGS_PATH,
            audit_path=AUDIT_PATH,
        )
        applied_count = sum(1 for item in updated if item.status == "applied")
        st.success(f"Applied {applied_count} approved edit(s).")
        st.rerun()

    risk_filter = st.multiselect(
        "Filter by Risk",
        options=["High", "Medium", "Low"],
        default=["High", "Medium", "Low"],
    )
    status_filter = st.multiselect(
        "Filter by Status",
        options=["pending", "approved", "rejected", "applied"],
        default=["pending", "approved"],
    )

findings = deduplicate_findings(load_findings(FINDINGS_PATH))
if not findings:
    st.info("No findings loaded. Click 'Run Full Audit & Draft Patches' in the sidebar.")
    st.stop()

selected_risks = set(risk_filter)
selected_statuses = set(status_filter)
visible = [
    f for f in findings if f.risk in selected_risks and f.status in selected_statuses
]

human_review = [
    f for f in visible if "needs human review" in f.reason.lower() or not f.proposed_edit
]
actionable = [
    f for f in visible if f not in human_review
]

st.write(
    f"Showing **{len(visible)}** of **{len(findings)}** finding(s) "
    f"({len(actionable)} with proposed patches, {len(human_review)} needing human review)."
)

if actionable:
    st.subheader("Proposed Patches")
    for f in actionable:
        with st.expander(f"[{f.risk}] {f.file}:{f.line} — {f.owner} ({f.status})", expanded=True):
            st.markdown(f"**Reason:** {escape_markdown_dollars(f.reason)}")
            st.markdown(f"**Policy trigger:** `{f.changed_claim}`")
            st.markdown("**Old text:**")
            st.text(f.affected_claim)
            st.markdown("**Proposed edit:**")
            st.text(f.proposed_edit)
            diff_text = format_diff(f)
            if diff_text:
                st.code(diff_text, language="diff", wrap_lines=True)

            if f.status == "pending":
                col1, col2 = st.columns(2)
                if col1.button("Approve", key=f"approve-{f.id}"):
                    record_decision(
                        finding_id=f.id,
                        action="approved",
                        reviewer=reviewer,
                        findings_path=FINDINGS_PATH,
                        audit_path=AUDIT_PATH,
                    )
                    st.rerun()
                if col2.button("Reject", key=f"reject-{f.id}"):
                    record_decision(
                        finding_id=f.id,
                        action="rejected",
                        reviewer=reviewer,
                        findings_path=FINDINGS_PATH,
                        audit_path=AUDIT_PATH,
                    )
                    st.rerun()

if human_review:
    st.subheader("Needs Human Review (No Auto-Patch)")
    for f in human_review:
        with st.expander(f"[{f.risk}] {f.file}:{f.line} — {f.owner} ({f.status})", expanded=True):
            st.markdown(f"**Reason:** {escape_markdown_dollars(f.reason)}")
            st.markdown("**Source text (no patch drafted):**")
            st.text(f.affected_claim)
            if f.status == "pending":
                if st.button("Mark Reviewed / Dismiss", key=f"reject-{f.id}"):
                    record_decision(
                        finding_id=f.id,
                        action="rejected",
                        reviewer=reviewer,
                        findings_path=FINDINGS_PATH,
                        audit_path=AUDIT_PATH,
                    )
                    st.rerun()
