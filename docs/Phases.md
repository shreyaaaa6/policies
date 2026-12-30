# Phases

Each phase ends with a **gate**: show the evidence, update the logs, ask for approval.

## Phase 0: Setup (Day 1)
Commits:
1. `docs: add project agent files`
2. `chore: add gitignore and env example`
3. `chore: scaffold package and pytest`

Exit: `pytest` runs, decisions D-003 to D-008 are approved or changed.

## Phase 1: Dataset and labels (Days 1-2)
Commits:
1. `data: add core policy documents`
2. `data: add downstream support and marketing docs`
3. `data: add traps and scope variants`
4. `data: add conflict labels`
5. `data: set aside held-out split`

Exit: 20-30 documents, every planted conflict and trap labelled.

## Phase 2: Claim extraction (Days 3-5)
Commits:
1. `feat(schema): add claim model`
2. `feat(ingest): split markdown with line numbers`
3. `feat(llm): add provider wrapper with cache`
4. `feat(extract): extract claims`
5. `test(extract): reject quotes missing from source`
6. `feat(store): save claims in sqlite`

Exit: all dev documents processed, every stored quote verified.

## Phase 3: Matching and evaluation (Days 6-8)
Commits:
1. `feat(eval): add precision and recall script`
2. `feat(baseline): add keyword search baseline`
3. `feat(match): retrieve candidates by embedding`
4. `feat(compare): compare numbers, dates and units`
5. `feat(compare): handle scope and paraphrases`
6. `docs(eval): record first measured results`

Exit: results on the dev set recorded. **Go/no-go:** if precision is under 70%, fix the engine before any UI.

## Phase 4: PR check and risk (Days 9-10)
Commits:
1. `feat(config): add owners and risk rules`
2. `feat(risk): score findings`
3. `feat(cli): check changed files`
4. `feat(report): render PR comment`
5. `ci: run ripple on pull requests`

Exit: a test PR gets one correct comment, and pushing again updates it.

## Phase 5: Audit, patches, review (Days 11-12)
Commits:
1. `feat(audit): scan all claims`
2. `feat(patch): draft minimal edits`
3. `feat(review): list findings with diffs`
4. `feat(review): approve or reject with audit record`
5. `feat(review): apply approved edits`

Exit: one fix goes from finding to approved commit.

## Phase 6: Hardening (Day 13)
Commits: one per bug, then `docs(eval): add held-out results`.
Exit: held-out set run and reported as is. **Feature freeze.**

## Phase 7: Docs and demo (Day 14)
Commits: `docs: update readme`, `docs: update whitepaper with results`, `docs: add demo script`.
Exit: backup demo recorded.

## Phase 8: Buffer and rehearsal (Day 15)
Exit: demo runs cleanly twice from a fresh clone.
