# Ripple

Unit tests for company policy: find documents made wrong by a policy change, rank them by risk, and draft minimal fixes for human approval.

## Setup (fresh clone)

```powershell
python -m pip install -e ".[dev]"
# Or ensure pytest, pydantic, pyyaml, scikit-learn, numpy, python-dotenv, openai, google-genai, streamlit are installed
```

Copy `.env.example` to `.env` and set your LLM provider credentials if running live extraction:

```env
LLM_PROVIDER=groq
LLM_API_KEY=your_key_here
LLM_MODEL=openai/gpt-oss-20b
```

## Run tests

```powershell
python -m pytest -v
```

## CLI usage

1. **Extract & index verified claims into SQLite (`ripple.db`)** (requires `.env` with `LLM_API_KEY`):
   ```powershell
   python -m ripple.cli index --docs-root data/docs --db ripple.db
   ```
2. **Check changed policy files (PR check + sticky PR comment):**
   ```powershell
   python -m ripple.cli check --files data/docs/policies/refund-policy.md --out findings.json --comment-out pr_comment.md
   ```
3. **Run full-corpus audit & draft minimal patches:**
   ```powershell
   python -m ripple.cli audit --draft-patches --out findings.json
   ```

## Open the local policy impact checker UI

```powershell
streamlit run app/review.py
```

In the UI:
1. Pick a policy file from `data/docs/policies/`.
2. Edit its text and click **Check impact** (requires `ripple.db` to be indexed via `python -m ripple.cli index`).
3. Inspect affected documents (with `file`, `line`, `current text`, `suggested text`, and `ripple.yaml` risk + reason) and **Check manually** items (no auto-patch), filter current results by `High`/`Medium`/`Low`, and click **Restore sample documents** to restore any UI-edited policy files from their first backup.

## Measured Results (Dev Data)

| System | Dataset | Precision | Recall | Trap Rate |
|---|---|---|---|---|
| Keyword baseline | `labels_dev.jsonl` | 42.9% (9/21) | 75.0% (9/12) | 100.0% (6/6) |
| ClaimStore audit (`openai/gpt-oss-20b`) | Combined dev + contaminated held-out (`27` labels) | **100.0% (14/14)** *(initial)* -> **100.0% (17/17)** *(all 24 docs)* | **94.4% (17/18)** | **0.0% (0/9)** |
