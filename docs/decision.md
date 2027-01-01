# Decisions
Status: Accepted, Proposed (needs Shreya's approval), Replaced.

| ID | Decision | Why | Trade-off | Status |
|---|---|---|---|---|
| D-001 | Build Ripple, solo, in 15 days | Clear problem and demo | Tight scope | Accepted |
| D-002 | Work phase-wise, small commits, ask first | Traceability and control | Slower per step | Accepted |
| D-003 | GitHub and Markdown only | One integration done well | No Notion or Docs yet | Accepted |
| D-004 | One claim index for PR check and audit | One engine, two features | Extraction errors affect both | Accepted |
| D-005 | Python, SQLite, Streamlit, GitHub Actions | Fast solo build, no server | Limited scale and UI | Accepted |
| D-006 | Code compares values; rules set risk | Explainable | Rules need upkeep | Accepted |
| D-007 | Review runs locally; approved edits become commits | GitHub inline suggestions only work on lines in the PR diff, not untouched files | No hosted review page | Replaced |
| D-008 | Choose model provider after a small test on dev documents | Compare accuracy and limits | Costs part of Day 3 | Accepted |
| D-009 | Use Groq `openai/gpt-oss-20b` for claim extraction | Available on configured Groq key and passed 3-doc quote check | Smaller model; can switch via `LLM_MODEL` in `.env` | Accepted |
| D-010 | Interactive policy-editor UI with ClaimStore-only matching, `ripple.yaml` risk + reason, and first-edit backup restore | Simpler demo flow; never edits downstream docs; no keyword guesswork | Requires `ripple.db` to be indexed before checking | Accepted |
| D-011 | Separate `backup_retention` and `audit_observation_window` from `data_retention` and `audit_log_retention` in `ALLOWED_SUBJECTS` | Prevents soft-delete retention changes from matching backup snapshots or SOC 2 audit windows | Requires re-indexing `ripple.db` | Accepted |
| D-012 | Drop GitHub PR check; the Streamlit website is the product (replaces only the PR-check parts of D-004 and D-005; the ClaimStore claim index stays) | Focuses the product on interactive policy-impact checking in the website | No automated GitHub PR comments | Accepted |
| D-013 | Replace Streamlit UI with a custom FastAPI + vanilla HTML/CSS/JS web page (`web/`) matching `design/Main.png` | Full control over layout, word-level diff highlights, and responsive design with no build step | Keep `app/review.py` temporarily until confirmed | Accepted |
| D-014 | Allow single-line **Approve & Apply** and **Reject** in the web UI (replaces the earlier rule that other documents are never edited; they change ONLY on Approve & Apply) | Lets users apply verified one-line fixes directly with atomic writes, line-ending preservation, index updates, audit logging, and full backup restore | Requires `ClaimStore` re-indexing after each applied patch | Accepted |

## New decision template
ID, date, context, options, choice, trade-off, status.

