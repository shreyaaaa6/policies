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
| D-007 | Review runs locally; approved edits become commits | GitHub inline suggestions only work on lines in the PR diff, not untouched files | No hosted review page | Accepted |
| D-008 | Choose model provider after a small test on dev documents | Compare accuracy and limits | Costs part of Day 3 | Accepted |
| D-009 | Use Groq `openai/gpt-oss-20b` for claim extraction | Available on configured Groq key and passed 3-doc quote check | Smaller model; can switch via `LLM_MODEL` in `.env` | Accepted |

## New decision template
ID, date, context, options, choice, trade-off, status.

