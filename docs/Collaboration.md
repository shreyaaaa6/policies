# Collaboration: how Shreya and the AI agent work

## Roles
| Shreya | Agent |
|---|---|
| Approves plans and phase gates | Proposes plans with trade-offs |
| Writes or checks the dataset labels | Drafts code, tests and docs |
| Reviews every diff | Explains every diff |
| Owns scope and the final pitch | Flags risks and schedule slips |

## Session routine
1. Agent reads the project files and states the current phase.
2. Agent sends an approval request.
3. Shreya approves, edits or rejects.
4. Agent implements one task, tests it, shows the diff.
5. Shreya approves the commit.
6. Agent updates logs and backlog.

## Branching
`main` always runs. One branch per phase (`phase/2-extraction`), merged with a merge commit after the gate so small commits survive.

## When blocked
After two failed attempts, stop. Report what was tried and give options with a recommendation.

## When behind schedule
Cut in this order: exposure badge, dashboard styling, review UI (use a CLI command instead). Never cut evaluation or the approval step.
