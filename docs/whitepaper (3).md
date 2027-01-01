# Ripple: Unit Tests for Company Policy

**Whitepaper · Version 1.0 · 30 December 2026**
**Author:** Shreya (solo developer) · **Build window:** 15 days

## 1. Summary

Ripple finds the documents that a policy change has made wrong. When a policy is edited in a GitHub pull request, Ripple checks the related documents, lists the conflicts by risk, and drafts fixes for a human to approve. It can also audit a whole knowledge base for conflicts that already exist.

## 2. The problem

The same rule is repeated across many documents: terms of service, help pages, email templates, training slides and checklists. When the rule changes, someone has to remember every copy.

**Example:** the refund window changes from 30 to 15 days. The policy is updated, but the automated refund email still says "a full month".

The likely results are:

- Customers receive promises the company no longer intends to keep.
- Staff follow outdated instructions.
- Teams spend time searching and checking by hand.
- Legal and compliance exposure grows.

Plain text search is not enough. It misses paraphrases ("a full month") and wrongly matches unrelated rules ("30-day free trial").

## 3. The solution

Ripple turns every document into **claims**, which are small structured facts.

| Field | Example |
|---|---|
| Subject | Refund |
| Attribute | Request window |
| Value | 30 days |
| Scope and conditions | All customers |
| Source | `emails/refund.md`, line 12 |

Two claims conflict when their subject and attribute match, their scopes overlap and their values disagree.

### How it works

1. **Ingest:** read the Markdown files and split them into sections.
2. **Extract:** a language model returns claims in a fixed format, each with its exact source sentence.
3. **Retrieve:** find candidate claims on the same topic using embeddings.
4. **Compare:** code checks numbers, dates and units. The model judges only wording that code cannot.
5. **Score:** fixed rules assign a risk level.
6. **Patch:** draft the smallest edit that resolves the conflict.
7. **Review:** the document owner approves or rejects it.

## 4. Features

### Core (must ship)

| Feature | What it does |
|---|---|
| Claim index | Stores claims with their sources in SQLite (`ripple.db`). |
| Interactive Impact Checker | Edit a policy in the website, detect changed values, and search other documents for matching subject and scope. |
| Risk scoring | Labels each conflict using fixed rules in `ripple.yaml` (legal/customer-facing = High, internal = Medium, other = Low). |
| Suggested edits & apply | Shows current and suggested text side by side; **Approve & Apply** patches only that single line atomically, updates the index, and logs to `audit_log.jsonl`. **Reject** dismisses without touching files. |
| Owner tagging | Routes each finding to Legal, Support, or Marketing. |
| Safe restore | Restores edited sample policies, patched documents, and their index entries from their first pre-edit backup after in-page confirmation. |

### Future Work / Roadmap (after the hackathon)

- GitHub PR check and automated PR comments.
- Full-corpus Health Audit and one-click approval/commit workflow.
- Notion and Google Docs connectors.
- PDF and Word support.
- Slack alerts, logins and roles.
- Regional and multilingual policies.

### Risk levels

| Level | Applies to | Examples |
|---|---|---|
| 🔴 High | Legal or customer-facing | Terms, refund email, help centre |
| 🟡 Medium | Internal guidance | Training slide, onboarding checklist |
| 🟢 No action | Not a real conflict | "30-day free trial" after a refund change |

## 5. Tech stack

| Layer | Choice | Reason |
|---|---|---|
| Language | Python | One language for the whole project |
| Automation | GitHub Actions | Runs on each PR with no server to host |
| Language model | Hosted LLM API (for example Groq), behind one wrapper | Easy to swap providers |
| Output validation | Pydantic | Rejects badly formed claims |
| Embeddings | Sentence Transformers | Runs locally |
| Storage | SQLite | Simple and enough for this scale |
| Interface | Streamlit | Fast to build the audit and review screens |
| Configuration | YAML | Document owners, types and risk rules |
| Testing | Pytest and a labelled dataset | Measures accuracy and catches regressions |

## 6. Market scope

### Target users

The first target is small and mid-sized software and e-commerce companies that keep documentation in Git. Later users could include support, HR, legal and compliance teams in any business with many policy documents.

### Market context

Published estimates put the global **policy management software** market at roughly USD 1.8 to 2.1 billion in 2025 ([Emergen Research](https://www.emergenresearch.com/industry-report/policy-management-software-market), [IMARC](https://www.researchandmarkets.com/reports/5946798/policy-management-software-market-size-share)). Definitions differ and some publishers report far higher figures. This is an adjacent market, not the revenue Ripple can expect to reach.

### Existing work

| Name | What it offers |
|---|---|
| [Leena AI Conflict Analysis](https://docs.leena.ai/docs/conflict-analysis-beta) (beta) | Scans a knowledge base for conflicting policies. Fixes are manual. |
| [CitedKB](https://citedkb.com/white-paper) | Finds contradictions between documents and supports review by owners. |
| [Wolfia](https://wolfia.com/products/knowledge-base-agent) | Syncs company sources and flags contradictions. |
| [CLASH](https://arxiv.org/html/2611.36774v1) (research) | Two-stage model framework for contradictions across policy documents. |

Contradiction detection is therefore **not new**. Ripple's focus is narrower:

- The check runs **at the moment of change**, inside the pull request.
- Risk labels come from rules that can be inspected.
- Every finding cites its source sentence, and every fix needs approval.
- Accuracy is measured and reported, including on trap cases.

This comparison is based on a brief search of public pages, not hands-on testing.

### Possible business model

A free tier for small repositories, with paid team plans for connectors, roles and audit history. This is untested.

## 7. Evaluation plan

**Dataset:** 20–30 fictional company documents containing:

- Direct conflicts ("30 days" vs. "15 days")
- Paraphrased conflicts ("a full month")
- Traps ("30-day free trial")
- Scope differences (premium vs. standard customers)

| Metric | Question it answers | Target |
|---|---|---|
| Precision | How many flagged conflicts are real? | 85% or more |
| Recall | How many planted conflicts are found? | 80% or more |
| Trap false positives | How many traps get flagged? | 10% or less |
| Check time | How long does a PR check take? | Under 2 minutes |

These are targets, not results. Keep some documents aside and do not tune on them. Compare Ripple against keyword search to show what it adds.

## 8. Fifteen-day plan

| Days | Phase | Done when |
|---|---|---|
| 1–2 | Dataset and labels | Conflicts and traps are labelled |
| 3–5 | Claim extraction | Claims are valid and cite real sentences |
| 6–8 | Matching and evaluation | Precision and recall are measured |
| 9–10 | PR check and risk rules | A test PR gets a correct comment |
| 11–12 | Audit, patches and review | A fix can be approved and committed |
| 13 | Hardening | Failure cases are handled; features freeze |
| 14 | Documentation and demo | A recorded backup demo exists |
| 15 | Buffer and rehearsal | The demo runs cleanly twice |

## 9. Risks and safeguards

| Risk | Safeguard |
|---|---|
| False alarms | Scope matching, trap tests, source citations |
| Missed conflicts | Report recall openly; never claim full coverage |
| Model invents a claim | Verify the quoted sentence exists in the file |
| Instructions hidden in documents | Treat document text as data; give the model no write access |
| Confidential data | Use fictional data; offer local models later |
| API limits or outage | Cache results; keep a recorded demo |
| Unsafe edits | Nothing is committed without approval |

Ripple assists review. It does not give legal advice or decide which of two conflicting policies is correct.

## 10. Demo script

1. Change the refund window from 30 to 15 days and open a PR.
2. Ripple flags the refund email, help page and training slide by risk.
3. It leaves the 30-day free trial alone.
4. Approve one patch and show the audit record.
5. Run the Health Audit and reveal a support-hours conflict nobody edited.
6. Close with the measured precision and recall.

## 11. Measured Results (Dev Data)

Evaluated on the 24-document KiteDesk dev corpus (`data/labels_dev.jsonl` + contaminated `data/labels_heldout.jsonl`, 18 conflicts and 9 traps/scope variants, counted as dev data):

- **Keyword search baseline** (`labels_dev.jsonl`): Precision **42.9% (9/21)**, Recall **75.0% (9/12)**, Trap rate **100.0% (6/6)**.
- **Ripple ClaimStore audit** (`openai/gpt-oss-20b` extraction + deterministic code comparison + `ripple.yaml` risk rules): Precision **100.0% (17/17)**, Recall **94.4% (17/18)**, Trap rate **0.0% (0/9)**. The single miss (`H-03`) is a document line that already matches the policy (`12-hour`).
- **Note:** A fresh unseen held-out set will be evaluated separately outside this dev corpus.
