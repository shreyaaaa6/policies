# Ripple Demo Script

1. **Run the test suite:**
   ```powershell
   python -m pytest -v
   ```
   Confirm all 35 tests pass offline.

2. **Index documents (if `ripple.db` is not already populated):**
   ```powershell
   python -m ripple.cli index --docs-root data/docs --db ripple.db
   ```

3. **Open the local Policy Impact Checker website:**
   ```powershell
   streamlit run app/review.py
   ```
   - Select `policies/security-policy.md`, change the soft-delete period from `30 days` to `15 days`, and click **Check impact**.
   - Show that `support/account-deletion.md` and `marketing/security-overview.md` are flagged with `High` risk (`Customer-facing document`), while the EU audit-log rule is not flagged.
   - Filter current results by `High` / `Medium` / `Low`, and inspect the **Check Manually** section if present.
   - Click **Restore sample documents** to restore the edited policy file from its first backup.
