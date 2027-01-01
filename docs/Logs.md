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

## 2026-12-30 | Day 1 | Phase 3
Task: R-07 Evaluation script and baseline, R-08 Matching and comparison.
Approved by Shreya: yes.
Done: implemented `ripple/eval.py`, `ripple/baseline.py` (keyword search), `ripple/match.py` (TF-IDF/dense candidate retrieval), and `ripple/compare.py` (deterministic code comparison of numbers, dates, units, paraphrases, and scope/trap filtering). Recorded first dev-set results in `docs/Evaluation.md`.
Commits: `af10ad8` (`feat(eval): add precision and recall script`), `d2f35ec` (`feat(baseline): add keyword search baseline`), `a28952c` (`feat(match): retrieve candidates by embedding`), `8b08500` (`feat(compare): compare numbers, dates and units`), `d7240e9` (`feat(compare): handle scope and paraphrases`), `657fac0` (`fix(compare): refine topic matching and heading ingestion`), `docs(eval): record first measured results`.
Tests / results: `python -m pytest -v` -> 17 passed. Dev set (`data/labels_dev.jsonl`): Baseline Precision 42.9% (9/21), Recall 75.0% (9/12), Trap rate 100.0% (6/6); Ripple engine Precision 80.0% (12/15), Recall 100.0% (12/12), Trap rate 0.0% (0/6). Passes 70% Go/no-go gate.
Problems: none.
Next: request approval for Phase 4 (PR check and risk).

## 2026-12-30 | Day 1 | Phase 4
Task: R-09 Risk rules and owners, R-10 PR comment via GitHub Actions.
Approved by Shreya: yes.
Done: added `ripple.yaml`, `ripple/risk.py`, `ripple/cli.py`, `ripple/report.py`, and `.github/workflows/ripple.yml` with sticky PR comment updates and fork-PR skip.
Commits: `3426d8b` (`feat(config): add owners and risk rules`), `12f1f39` (`feat(risk): score findings`), `edded4d` (`feat(cli): check changed files`), `1a00f57` (`feat(report): render PR comment`), `ci: run ripple on pull requests`.
Tests / results: `python -m pytest -v` -> 20 passed.
Problems: live GitHub PR comment not yet triggered because repo has not been pushed yet.
Next: proceed to Phase 5 (Audit, patches, review).

## 2026-12-30 | Day 1 | Phase 5
Task: R-11 Health audit, R-12 Patch drafts, R-13 Review and audit record.
Approved by Shreya: yes.
Done: implemented `ripple/audit.py`, `ripple/patch.py`, `ripple/review.py`, and the local Streamlit review UI in `app/review.py` with diff viewing, approve/reject decisions, append-only `audit_log.jsonl`, and safe edit application.
Commits: `2507bc7` (`feat(audit): scan all claims`), `d4e240b` (`feat(patch): draft minimal edits`), `1fd4189` (`feat(review): list findings with diffs`), `61a1d5c` (`feat(review): approve or reject with audit record`), `feat(review): apply approved edits`.
Tests / results: `python -m pytest -v` -> 24 passed; `app/review.py` compiles cleanly.
Problems: none.
Next: run `streamlit run app/review.py` locally to review, or request approval for Phase 6 (Hardening and held-out evaluation).

## 2026-12-31 | Day 2 | Held-out Contamination Notice
Task: label current 34 baseline findings.
Approved by Shreya: yes (logging contamination as instructed).
Done: inspected the 34 findings from `run_full_audit()` and cross-referenced `data/labels_heldout.jsonl`.
Tests / results: none (no code changes).
Problems: `data/labels_heldout.jsonl` was viewed/used during baseline inspection and is now **contaminated**. Per Shreya's instruction, it is counted as dev data from now on; Shreya will create a fresh held-out replacement outside this repo.
Next: wait for Shreya's confirmation on the corrected 34-finding baseline table before recording `docs/Evaluation.md` or changing code.

## 2026-12-31 | Day 2 | 24-Doc Extraction & Dev Audit
Task: fix scope `"all"` compatibility, run 24-doc extraction (`openai/gpt-oss-20b`), and evaluate audit on dev data.
Approved by Shreya: yes.
Done: fixed `_scopes_compatible` (`1497053`), extracted 67 verified claims across 24 docs into `ripple.db` (2 chunk JSON parse rejections), ran full audit on dev + contaminated held-out labels, and recorded results in `docs/Evaluation.md`.
Commits: `c1b65b1` (`docs(eval): record 34-finding full-audit baseline`), `b017442` (`feat(extract): constrain subjects, attributes, scope, and strip N: prefix`), `d1c5d92` (`fix(llm): set groq default model to openai/gpt-oss-20b`), `301af5a` (`docs(decision): record Groq openai/gpt-oss-20b model choice`), `1497053` (`fix(compare): allow scope all to match any specific plan`), `docs(eval): record 24-doc extraction and dev audit results`.
Tests / results: `python -m pytest -v` -> 27 passed. Audit on combined dev+contaminated set: Precision `14/14` (100.0%), Recall `14/18` (77.8%), Trap rate `0/9` (0.0%).
Problems: 4 misses (`C-05`, `C-09`, `H-03`, `H-04`) due to section-heading subject/scope inference and `enterprise-onepager.md:6` already matching `12-hour`. Note: commit `1497053` was made without a separate prior plan check for that exact edit; logged here for traceability.
Next: wait for Shreya's instructions (stopped before any further code changes or patches).

## 2026-12-31 | Day 2 | ClaimStore Audit, Review Polish & Docs
Task: wire ClaimStore into audit/PR check, fix review UI, test E2E flow and PR comment locally, harden errors, update docs, and verify fresh clone.
Approved by Shreya: yes.
Done: hardened `llm.py` (429 backoff + clear errors) and `extract.py` (JSON retry); wired `ClaimStore` into `audit.py` and `cli.py`; fixed `app/review.py` (`$` escaping, wrapped diffs, risk filter, deduplication, separate Needs Human Review section); added E2E temp-copy and local PR comment tests; updated `README.md`, `docs/README.md`, `docs/whitepaper (3).md`, `docs/demo.md`, `docs/Evaluation.md`, and `docs/backlog.md`.
Commits: `b52d5cb`, `fdf0614`, `3b14121`, `21b6f76`, `25af32d`, `docs: update readme, whitepaper, and demo script`.
Tests / results: `python -m pytest -v` -> 33 passed. ClaimStore audit on dev+contaminated set: Precision `17/17` (100.0%), Recall `17/18` (94.4%), Trap rate `0/9` (0.0%).
Problems: `R-16` (unseen held-out evaluation) remains `BLOCKED` until Shreya provides the fresh external held-out set; live GitHub Actions PR comment not yet triggered until pushed to GitHub.
Next: verify fresh local clone using `README.md` steps.

## 2026-12-31 | Day 2 | UI Redesign & ClaimStore Unification
Task: redesign Streamlit UI for interactive policy editing + impact check, remove old keyword matching, add doc-type risk reasons in `ripple.yaml`, add first-backup restore, and index docs in GitHub Actions workflow.
Approved by Shreya: yes.
Done: updated `docs/decision.md` (`D-010`), `.gitignore` (`.ripple_backups/`), `ripple.yaml`, `ripple/risk.py`, `ripple/compare.py`, `ripple/cli.py`, `ripple/audit.py`, `ripple/review.py`, `app/review.py`, `.github/workflows/ripple.yml`, `README.md`, `docs/demo.md`, and tests (`test_match_compare.py`, `test_risk_report.py`, `test_audit_patch_review.py`).
Tests / results: `python -m pytest -v` -> 34 passed; `app/review.py` compiles cleanly.
Problems: none. Left uncommitted locally per Shreya's instruction (no `git init`, no `git commit`, no `git push`).
Next: Shreya can open the UI with `streamlit run app/review.py` and test GitHub Actions on a PR after pushing.

## 2027-01-01 | Day 3 | Custom Web UI (FastAPI + Vanilla JS)
Task: replace Streamlit UI with custom FastAPI + HTML/CSS/JS web page matching `design/Main.png`.
Approved by Shreya: yes.
Done: added `web/server.py`, `web/index.html`, `web/styles.css`, `web/app.js`, and `tests/test_web_server.py`; updated `README.md` and `docs/decision.md` (`D-013`). Kept `app/review.py` until Shreya confirms the new page works.
Commits: `feat(web): add FastAPI server and custom web UI matching design mockup`.
Tests / results: `python -m pytest -v` -> 38 passed. Note: Chrome DevTools browser inspection was blocked (`DevToolsActivePort` not enabled on this machine).
Next: Shreya starts the page with `python -m web.server` and verifies it in her browser at `http://127.0.0.1:8000`.

## 2027-01-01 | Day 3 | Approve & Apply, Reject, Audit Log & Full Restore
Task: add Approve & Apply and Reject buttons to each result card in the FastAPI web page, with atomic single-line patching, index updates, audit logging, and full restore.
Approved by Shreya: yes.
Done: updated `ripple/schema.py`, `ripple/review.py`, `web/server.py`, `web/index.html`, `web/styles.css`, `web/app.js`, `tests/test_web_server.py`, `README.md`, `docs/whitepaper (3).md`, and `docs/decision.md` (`D-014`).
Commits: `feat(web): add Approve & Apply, Reject, audit logging, and full restore`.
Tests / results: `python -m pytest -v` -> 41 passed. Verified live Uvicorn `POST /api/check`, `/api/apply`, `/api/reject`, `/api/restore` on temporary copies.
Next: Shreya starts the page with `python -m web.server` and opens `http://127.0.0.1:8000`.

## 2027-01-01 | Day 3 | Drop GitHub PR Check
Task: drop GitHub PR check (`R-10`) and focus the product on the Streamlit website while keeping the ClaimStore claim index and `ripple/report.py`.
Approved by Shreya: yes.
Done: deleted `.github/workflows/ripple.yml`; added `D-012` to `docs/decision.md`; marked `R-10` as `DROPPED` in `docs/backlog.md`; updated `docs/whitepaper (3).md` (moving PR check, Health Audit, and approval flow to Future Work), `README.md`, and `docs/demo.md`.
Next: confirm `.env` is untracked, run `pytest`, re-index `ripple.db`, verify `30 -> 15` on a temporary copy, and commit in one commit.
