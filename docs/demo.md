# Ripple Demo Script

1. **Run the test suite:**
   ```powershell
   python -m pytest -v
   ```
   Confirm all 33 tests pass offline.

2. **Simulate a policy PR check locally:**
   ```powershell
   python -m ripple.cli check --files data/docs/policies/refund-policy.md --out findings.json --comment-out pr_comment.md
   ```
   Show `pr_comment.md`: it flags `support/refund-howto.md`, `emails/refund-confirmation.md`, and `marketing/faq.md`, tags owners from `ripple.yaml`, and leaves `support/enterprise-refunds.md` and `support/legacy-2024-archive.md` alone.

3. **Run the full audit and open the local review UI:**
   ```powershell
   streamlit run app/review.py
   ```
   - Click **Run Full Audit & Draft Patches** in the sidebar.
   - Filter by **High** / **Medium** / **Low** risk.
   - Inspect wrapped diffs (`$15` -> `$19`, `30-day` -> `14-day`, `25 GB` -> `50 GB`, `72 hours` -> `48 hours`) and the separate **Needs Human Review (No Auto-Patch)** section.
   - Approve a finding, click **Apply Approved Edits**, and show the append-only `audit_log.jsonl` record.

4. **Close with measured dev-set results:**
   - Keyword baseline: **42.9% (9/21)** precision, **75.0% (9/12)** recall, **100.0% (6/6)** trap rate.
   - Ripple ClaimStore audit: **100.0% (17/17)** precision, **94.4% (17/18)** recall, **0.0% (0/9)** trap rate.
