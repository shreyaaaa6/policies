# Logs
Append only. Newest at the bottom. Never edit old entries; add a correction.

## Template
```
## YYYY-MM-DD | Day N | Phase N
Task: 
Approved by Shreya: yes/no
Done:
Commits:
Tests / results:
Problems:
Next:
```

## 2026-12-30 | Planning | Before Phase 0
Task: define the project.
Done: whitepaper drafted; agent files drafted.
Commits: none yet.
Tests / results: none yet. No code written.
Next: review decisions, then request approval for Phase 0.

## 2026-12-30 | Day 1 | Phase 0
Task: R-01 Repo scaffold and tests.
Approved by Shreya: yes (proceeded with Phase 0 and remote origin https://github.com/shreyaaaa6/company.git).
Done: initialized local git repo on main with remote origin; committed docs and config; scaffolded pyproject.toml, ripple/__init__.py, and tests/test_smoke.py.
Commits: 932aee9 (`docs: add project agent files`), 1c5ade7 (`chore: add gitignore and env example`), 5a6e7a0 (`chore: scaffold package and pytest`).
Tests / results: `python -m pytest -v` -> 1 passed in 0.04s.
Problems: none. Decisions D-003 to D-008 still need explicit approval or changes to close the Phase 0 gate.
Next: confirm D-003 to D-008, push to origin if requested, and request approval for Phase 1.

## 2026-12-30 | Day 1 | Phase 0 (Gate)
Task: close Phase 0 gate.
Approved by Shreya: yes (accepted D-003 to D-008 and approved push to origin).
Done: marked D-003 to D-008 as Accepted in `docs/decision.md`; pushed `main` to `origin`.
Commits: `docs: accept decisions D-003 to D-008`.
Tests / results: `python -m pytest -v` -> 1 passed.
Problems: none.
Next: request approval for Phase 1 (Dataset and labels).

## 2026-12-30 | Day 1 | Phase 1
Task: R-02 Fictional document set & R-03 Labels, traps, held-out split.
Approved by Shreya: yes.
Done: created 24 Markdown documents under `data/docs/` (6 core policies, 12 downstream support/email/marketing docs, 6 traps/scope variants); labelled 18 dev items (12 conflicts, 6 traps/scope) in `data/labels_dev.jsonl` and 9 held-out items (6 conflicts, 3 traps/scope) in `data/labels_heldout.jsonl`.
Commits: `26e4f71` (`data: add core policy documents`), `afdce3b` (`data: add downstream support and marketing docs`), `395b073` (`data: add traps and scope variants`), `3c8c529` (`data: add conflict labels`), `data: set aside held-out split`.
Tests / results: verified all 24 document line numbers and JSONL label files; `python -m pytest -v` -> 1 passed.
Problems: none.
Next: request approval for Phase 2 (Claim extraction).

## 2026-12-30 | Day 1 | Phase 2
Task: R-04 Claim schema and ingestion, R-05 Model wrapper and cache, R-06 Extraction with quote check.
Approved by Shreya: yes.
Done: implemented `ripple/schema.py`, `ripple/ingest.py`, `ripple/llm.py` (with SQLite cache), `ripple/extract.py` (with verbatim quote verification and prompt-injection framing), and `ripple/store.py` (SQLite persistence), plus unit tests for all modules.
Commits: `5a2073e` (`feat(schema): add claim model`), `abd6ae1` (`feat(ingest): split markdown with line numbers`), `e5c34ed` (`feat(llm): add provider wrapper with cache`), `1db1c69` (`feat(extract): extract claims`), `8b5aa0e` (`test(extract): reject quotes missing from source`), `feat(store): save claims in sqlite`.
Tests / results: `python -m pytest -v` -> 10 passed.
Problems: `.env` / `LLM_API_KEY` not yet configured, so live LLM extraction across `data/docs/` has not been executed yet (tests use mock transport).
Next: configure `.env` to run live dev extraction (D-008) or request approval for Phase 3 (Matching and evaluation).
