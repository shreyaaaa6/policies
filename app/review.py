"""Local Streamlit Policy Impact Checker UI."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import streamlit as st

from ripple.cli import check_policy_edit
from ripple.review import (
    backup_policy_once,
    deduplicate_findings,
    escape_markdown_dollars,
    restore_backed_up_policies,
)

DOCS_ROOT = Path(os.getenv("RIPPLE_DOCS_ROOT", "data/docs"))
CONFIG_PATH = Path(os.getenv("RIPPLE_CONFIG_PATH", "ripple.yaml"))
DB_PATH = Path(os.getenv("RIPPLE_DB_PATH", "ripple.db"))
BACKUP_DIR = Path(os.getenv("RIPPLE_BACKUP_DIR", ".ripple_backups"))

st.set_page_config(page_title="Ripple — Policy Impact Checker", layout="wide")
st.title("Ripple — Policy Impact Checker")
st.caption("Edit a policy and check which indexed documents are affected.")

policy_files = sorted(
    p.resolve().relative_to(DOCS_ROOT.resolve()).as_posix()
    for p in (DOCS_ROOT / "policies").glob("*.md")
)

if not policy_files:
    st.error("No policy files found under policies/.")
    st.stop()


def _on_policy_change() -> None:
    chosen = st.session_state["selected_policy"]
    st.session_state["editor_text"] = (DOCS_ROOT / chosen).read_text(encoding="utf-8")
    st.session_state["impact_results"] = None
    st.session_state["impact_error"] = None
    st.session_state["restore_notice"] = None


def _on_restore_click() -> None:
    restored = restore_backed_up_policies(docs_root=DOCS_ROOT, backup_dir=BACKUP_DIR)
    chosen = st.session_state.get("selected_policy", policy_files[0])
    st.session_state["editor_text"] = (DOCS_ROOT / chosen).read_text(encoding="utf-8")
    st.session_state["impact_results"] = None
    st.session_state["impact_error"] = None
    if restored:
        st.session_state["restore_notice"] = (
            f"Restored {len(restored)} edited policy file(s): {', '.join(restored)}"
        )
    else:
        st.session_state["restore_notice"] = "No edited sample policy files needed restoring."


if "selected_policy" not in st.session_state or st.session_state["selected_policy"] not in policy_files:
    st.session_state["selected_policy"] = policy_files[0]
if "editor_text" not in st.session_state:
    st.session_state["editor_text"] = (
        DOCS_ROOT / st.session_state["selected_policy"]
    ).read_text(encoding="utf-8")

with st.sidebar:
    selected_policy = st.selectbox(
        "Policy File",
        options=policy_files,
        key="selected_policy",
        on_change=_on_policy_change,
    )
    st.subheader("Filter Current Results")
    show_high = st.checkbox("High", value=True)
    show_medium = st.checkbox("Medium", value=True)
    show_low = st.checkbox("Low", value=True)

selected_risks = {
    level
    for level, enabled in (("High", show_high), ("Medium", show_medium), ("Low", show_low))
    if enabled
}

policy_path = DOCS_ROOT / selected_policy
st.subheader(f"Editing: `{selected_policy}`")
edited_text = st.text_area(
    "Policy text",
    key="editor_text",
    height=260,
    label_visibility="collapsed",
)

col1, col2 = st.columns([1, 1])
check_clicked = col1.button("Check impact", type="primary")
col2.button("Restore sample documents", on_click=_on_restore_click)

if st.session_state.get("restore_notice"):
    st.success(st.session_state["restore_notice"])
    st.session_state["restore_notice"] = None

if check_clicked:
    backup_file = BACKUP_DIR / selected_policy
    baseline_text = (
        backup_file.read_text(encoding="utf-8")
        if backup_file.exists()
        else policy_path.read_text(encoding="utf-8")
    )
    st.session_state["impact_error"] = None
    if baseline_text.strip() == edited_text.strip():
        st.session_state["impact_results"] = None
        st.info("No changes detected in the policy text. Edit a value above, then click Check impact.")
    else:
        try:
            results = check_policy_edit(
                policy_rel_path=selected_policy,
                old_text=baseline_text,
                new_text=edited_text,
                docs_root=DOCS_ROOT,
                config_path=CONFIG_PATH,
                db_path=DB_PATH,
            )
            backup_policy_once(
                policy_rel_path=selected_policy,
                docs_root=DOCS_ROOT,
                backup_dir=BACKUP_DIR,
            )
            policy_path.write_text(edited_text, encoding="utf-8")
            st.session_state["impact_results"] = deduplicate_findings(results)
        except Exception as exc:
            st.session_state["impact_results"] = None
            st.session_state["impact_error"] = str(exc)

if st.session_state.get("impact_error"):
    st.error(st.session_state["impact_error"])

results = st.session_state.get("impact_results")
if results is not None:
    st.divider()
    if not results:
        st.info("No other documents are affected by this change.")
    else:
        visible = [f for f in results if f.risk in selected_risks]
        manual = [
            f for f in visible if f.reason.startswith("Check manually") or not f.proposed_edit
        ]
        affected = [f for f in visible if f not in manual]

        if not visible:
            st.write("No findings match the selected risk filter.")
        else:
            if affected:
                st.subheader(f"Affected Documents ({len(affected)})")
                for f in affected:
                    with st.expander(f"[{f.risk}] {f.file} : line {f.line}", expanded=True):
                        st.markdown(f"**Risk:** {f.risk} — {f.risk_reason}")
                        st.markdown(f"**Reason:** {escape_markdown_dollars(f.reason)}")
                        st.markdown("**Current text:**")
                        st.text(f.affected_claim)
                        st.markdown("**Suggested text:**")
                        st.text(f.proposed_edit)

            if manual:
                st.subheader(f"Check Manually ({len(manual)})")
                for f in manual:
                    with st.expander(f"[{f.risk}] {f.file} : line {f.line}", expanded=True):
                        st.markdown(f"**Risk:** {f.risk} — {f.risk_reason}")
                        st.markdown(f"**Reason:** {escape_markdown_dollars(f.reason)}")
                        st.markdown("**Current text (no automatic edit):**")
                        st.text(f.affected_claim)
