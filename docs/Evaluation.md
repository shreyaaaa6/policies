# Evaluation

## Label format
```json
{"id":"C-01","change":"refund window 30 to 15 days","file":"emails/refund.md","line":12,"type":"paraphrase","expected":"conflict"}
```
Types: direct, paraphrase, trap, scope.

## Metrics and targets (not results)
| Metric | Definition | Target |
|---|---|---|
| Precision | correct flags / all flags | at least 85% |
| Recall | conflicts found / labelled conflicts | at least 80% |
| Trap rate | traps flagged / all traps | at most 10% |
| PR check time | start to comment | under 2 min |

## Rules
Split off held-out changes on Day 2 and run them on Day 13. Report raw counts with percentages. Compare with keyword search.

## Results
| Date | Commit | Set | Precision | Recall | Trap rate | Notes |
|---|---|---|---|---|---|---|
| 2026-12-30 | `657fac0` | `dev` (keyword baseline) | 42.9% (9/21) | 75.0% (9/12) | 100.0% (6/6) | Flagged all 6 traps/scope variants; missed 3 paraphrases |
| 2026-12-30 | `657fac0` | `dev` (Ripple engine) | 80.0% (12/15) | 100.0% (12/12) | 0.0% (0/6) | Passes 70% Go/no-go gate; 3 unlabelled non-trap FPs |
