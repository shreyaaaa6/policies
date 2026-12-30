# Architecture

```mermaid
flowchart LR
  A[Markdown docs] --> B[Ingest] --> C[Extract claims] --> D[(SQLite index)]
  D --> E[Match and compare]
  E --> F[Risk rules] --> G[PR comment]
  F --> H[findings.json] --> I[Local review] --> J[Approved commit]
```

## Planned layout
```
ripple/            ingest, schema, llm, extract, store, match, compare, risk, patch, report, cli
app/review.py      Streamlit review screen
data/docs/         fictional company documents
data/labels/       dev and held-out labels
tests/
ripple.yaml        owners, document types, risk rules
.github/workflows/ripple.yml
```

## Claim
`id, subject, attribute, value, unit, scope, conditions, file, line, quote`

## Finding
`id, changed_claim, affected_claim, reason, risk, owner, proposed_edit, status`

## Audit record
`finding_id, action, reviewer, time, old_text, new_text` stored as append-only JSON lines in the repo.

## Flows
- **PR check:** extract claims from changed files, compare old and new values, search other documents, post or update one comment.
- **Audit:** group claims by subject and attribute, compare within each group.
- **Review:** run the CLI locally to produce findings, approve in the app, commit the edits.

## Limits
- CI starts fresh each run, so the index is rebuilt or restored from the Actions cache.
- PRs from forks do not receive secrets; Ripple skips them.
- The model has no write access to the repo.
