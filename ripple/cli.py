"""Command-line interface and shared ClaimStore comparison flows for Ripple."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from ripple.compare import (
    compare_stored_claims,
    filter_value_changed_claims,
    find_changed_line_numbers,
)
from ripple.extract import extract_claims
from ripple.ingest import split_markdown
from ripple.llm import LLMClient
from ripple.patch import attach_proposed_edits
from ripple.risk import RISK_ORDER, RiskConfig, load_risk_config, resolve_owner, score_risk_with_reason
from ripple.schema import Claim, Finding
from ripple.store import ClaimStore


def _changed_files_from_git(base_ref: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def build_findings_from_claims(
    *,
    policy_claims: list[Claim],
    downstream_claims: list[Claim],
    config: RiskConfig,
    docs_root: Path | None = None,
) -> list[Finding]:
    """Compare policy_claims against downstream_claims and return deduplicated, risk-scored Findings."""
    by_loc: dict[tuple[str, int], Finding] = {}

    for pc, dc, reason in compare_stored_claims(policy_claims, downstream_claims):
        loc = (dc.file, dc.line)
        is_manual = reason.startswith("Check manually")

        if loc in by_loc:
            existing = by_loc[loc]
            if existing.reason != reason and not existing.reason.startswith("Check manually"):
                by_loc[loc] = existing.model_copy(
                    update={
                        "reason": f"Check manually: ambiguous match ({existing.reason} | {reason})",
                        "proposed_edit": "",
                    }
                )
            continue

        risk, risk_reason = score_risk_with_reason(file_path=dc.file, config=config)
        owner = resolve_owner(dc.file, config)
        fid = hashlib.sha256(f"{dc.file}:{dc.line}:{reason}".encode("utf-8")).hexdigest()[:10]
        by_loc[loc] = Finding(
            id=f"fnd-{fid}",
            changed_claim=f"{pc.file}:{pc.line} ({pc.subject}: {pc.value} {pc.unit})".strip(),
            affected_claim=dc.quote,
            file=dc.file,
            line=dc.line,
            reason=reason,
            risk=risk,
            risk_reason=risk_reason,
            owner=owner,
        )

    findings = list(by_loc.values())
    if docs_root is not None:
        findings = attach_proposed_edits(findings, docs_root=docs_root)
        cleaned: list[Finding] = []
        for f in findings:
            if f.reason.startswith("Check manually"):
                cleaned.append(f.model_copy(update={"proposed_edit": ""}))
            elif not f.proposed_edit or f.proposed_edit.strip() == f.affected_claim.strip():
                cleaned.append(
                    f.model_copy(
                        update={
                            "reason": f"Check manually: {f.reason} (could not auto-draft distinct edit)",
                            "proposed_edit": "",
                        }
                    )
                )
            else:
                cleaned.append(f)
        findings = cleaned

    findings.sort(key=lambda f: (RISK_ORDER.get(f.risk, 9), f.file, f.line))
    return findings


def require_indexed_downstream_claims(store: ClaimStore) -> list[Claim]:
    """Return all indexed non-policy claims, raising RuntimeError if not yet indexed."""
    all_claims = store.list_claims()
    downstream = [c for c in all_claims if not c.file.startswith("policies/")]
    if not downstream:
        raise RuntimeError(
            "Other documents have not been indexed yet. Run `python -m ripple.cli index` first."
        )
    return downstream


def check_changed_files(
    *,
    docs_root: Path,
    changed_files: list[str],
    config: RiskConfig,
    db_path: Path = Path("ripple.db"),
) -> list[Finding]:
    """Check changed policy files against downstream Claims stored in ClaimStore."""
    store = ClaimStore(db_path)
    downstream_claims = require_indexed_downstream_claims(store)

    changed_rels: set[str] = set()
    for raw_path in changed_files:
        norm = raw_path.replace("\\", "/")
        rel = norm[len("data/docs/") :] if norm.startswith("data/docs/") else norm
        if rel.startswith("policies/"):
            changed_rels.add(rel)

    if not changed_rels:
        return []

    policy_claims = [c for c in store.list_claims() if c.file in changed_rels]
    return build_findings_from_claims(
        policy_claims=policy_claims,
        downstream_claims=downstream_claims,
        config=config,
        docs_root=docs_root,
    )


def check_policy_edit(
    *,
    policy_rel_path: str,
    old_text: str,
    new_text: str,
    docs_root: Path = Path("data/docs"),
    config_path: Path = Path("ripple.yaml"),
    db_path: Path = Path("ripple.db"),
    llm: LLMClient | None = None,
) -> list[Finding]:
    """Detect changed lines in an edited policy, extract their claims, and check impact against ClaimStore."""
    store = ClaimStore(db_path)
    downstream_claims = require_indexed_downstream_claims(store)

    changed_lines = find_changed_line_numbers(old_text, new_text)
    if not changed_lines:
        return []

    chunks = split_markdown(new_text, file=policy_rel_path)
    client = llm or LLMClient()
    extraction = extract_claims(chunks, client)
    changed_claims = filter_value_changed_claims(extraction.claims, old_text, new_text)
    if not changed_claims:
        return []

    cfg = load_risk_config(config_path)
    return build_findings_from_claims(
        policy_claims=changed_claims,
        downstream_claims=downstream_claims,
        config=cfg,
        docs_root=docs_root,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `python -m ripple.cli`."""
    parser = argparse.ArgumentParser(prog="ripple", description="Ripple policy drift checker.")
    sub = parser.add_subparsers(dest="command", required=True)

    check_p = sub.add_parser("check", help="Check changed files against downstream docs.")
    check_p.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    check_p.add_argument("--config", type=Path, default=Path("ripple.yaml"))
    check_p.add_argument("--db", type=Path, default=Path("ripple.db"))
    check_p.add_argument("--files", nargs="*", default=None, help="Explicit changed file paths.")
    check_p.add_argument("--base", default="origin/main", help="Git base ref for diff.")
    check_p.add_argument("--out", type=Path, default=Path("findings.json"))
    check_p.add_argument("--comment-out", type=Path, default=None)

    audit_p = sub.add_parser("audit", help="Scan all policy documents against downstream docs.")
    audit_p.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    audit_p.add_argument("--config", type=Path, default=Path("ripple.yaml"))
    audit_p.add_argument("--db", type=Path, default=Path("ripple.db"))
    audit_p.add_argument("--out", type=Path, default=Path("findings.json"))

    index_p = sub.add_parser("index", help="Extract and store verified claims into SQLite.")
    index_p.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    index_p.add_argument("--db", type=Path, default=Path("ripple.db"))

    args = parser.parse_args(argv)
    if args.command == "index":
        from ripple.ingest import ingest_directory

        chunks = ingest_directory(args.docs_root)
        res = extract_claims(chunks, LLMClient())
        store = ClaimStore(args.db)
        store.clear()
        saved = store.save_claims(res.claims)
        print(f"Indexed {saved} claim(s) from {len(chunks)} chunk(s) (rejected: {res.rejected_count}).")
        return 0

    if args.command == "check":
        cfg = load_risk_config(args.config)
        files = args.files if args.files is not None else _changed_files_from_git(args.base)
        findings = check_changed_files(
            docs_root=args.docs_root,
            changed_files=files,
            config=cfg,
            db_path=args.db,
        )
        args.out.write_text(
            json.dumps([f.model_dump() for f in findings], indent=2),
            encoding="utf-8",
        )
        if args.comment_out is not None:
            from ripple.report import render_pr_comment

            args.comment_out.write_text(render_pr_comment(findings), encoding="utf-8")
        print(f"Ripple check complete: {len(findings)} finding(s) written to {args.out}")
        return 0

    if args.command == "audit":
        from ripple.audit import run_full_audit

        findings = run_full_audit(
            docs_root=args.docs_root,
            config_path=args.config,
            db_path=args.db,
        )
        args.out.write_text(
            json.dumps([f.model_dump() for f in findings], indent=2),
            encoding="utf-8",
        )
        print(f"Ripple audit complete: {len(findings)} finding(s) written to {args.out}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
