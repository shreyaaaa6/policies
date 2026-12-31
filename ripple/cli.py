"""Command-line interface for Ripple PR checks and local audits."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from ripple.compare import (
    extract_quantities,
    find_conflicts_for_change,
    normalize_paraphrases,
)
from ripple.match import collect_candidate_lines
from ripple.risk import RISK_ORDER, RiskConfig, load_risk_config, resolve_owner, score_risk
from ripple.schema import Finding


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


def _build_policy_queries(policy_path: Path, rel_path: str) -> list[str]:
    """Derive change-style queries for each quantity category on every policy line."""
    queries: list[str] = []
    section = ""
    for line in policy_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            section = stripped.lstrip("# ").strip()
            continue
        if stripped.lower().startswith("effective date"):
            continue
        qtys = extract_quantities(normalize_paraphrases(stripped))
        if not qtys:
            continue
        seen_cats: set[str] = set()
        for q in qtys:
            if q.category in seen_cats:
                continue
            seen_cats.add(q.category)
            prefix = f"{rel_path} [{section}]" if section else rel_path
            queries.append(f"{prefix}: {stripped} to {q.raw}")
    return queries


def check_changed_files(
    *,
    docs_root: Path,
    changed_files: list[str],
    config: RiskConfig,
) -> list[Finding]:
    """Check changed policy files against all downstream docs and return ranked Findings."""
    candidates = collect_candidate_lines(docs_root, exclude_policies=True)
    line_lookup = {(c.file, c.line): c.text for c in candidates}
    by_loc: dict[tuple[str, int], Finding] = {}

    for raw_path in changed_files:
        norm = raw_path.replace("\\", "/")
        if norm.startswith("data/docs/"):
            rel = norm[len("data/docs/") :]
        else:
            rel = norm
        if not rel.startswith("policies/"):
            continue
        full_path = docs_root / rel
        if not full_path.exists():
            continue

        for query in _build_policy_queries(full_path, rel):
            flags = find_conflicts_for_change(query, candidates)
            for flag in flags:
                loc = (flag.file, flag.line)
                if loc in by_loc:
                    existing = by_loc[loc]
                    if existing.reason != flag.reason and "ambiguous" not in existing.reason:
                        by_loc[loc] = existing.model_copy(
                            update={
                                "reason": f"ambiguous match (needs human review): {existing.reason} | {flag.reason}",
                                "proposed_edit": "",
                            }
                        )
                    continue

                risk = score_risk(
                    file_path=flag.file,
                    change=flag.change,
                    reason=flag.reason,
                    config=config,
                )
                owner = resolve_owner(flag.file, config)
                fid = hashlib.sha256(
                    f"{flag.file}:{flag.line}:{flag.reason}".encode("utf-8")
                ).hexdigest()[:10]
                by_loc[loc] = Finding(
                    id=f"fnd-{fid}",
                    changed_claim=query,
                    affected_claim=line_lookup.get(loc, ""),
                    file=flag.file,
                    line=flag.line,
                    reason=flag.reason,
                    risk=risk,
                    owner=owner,
                )

    findings = list(by_loc.values())
    findings.sort(key=lambda f: (RISK_ORDER.get(f.risk, 9), f.file, f.line))
    return findings


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `python -m ripple.cli`."""
    parser = argparse.ArgumentParser(prog="ripple", description="Ripple policy drift checker.")
    sub = parser.add_subparsers(dest="command", required=True)

    check_p = sub.add_parser("check", help="Check changed files against downstream docs.")
    check_p.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    check_p.add_argument("--config", type=Path, default=Path("ripple.yaml"))
    check_p.add_argument("--files", nargs="*", default=None, help="Explicit changed file paths.")
    check_p.add_argument("--base", default="origin/main", help="Git base ref for diff.")
    check_p.add_argument("--out", type=Path, default=Path("findings.json"))
    check_p.add_argument("--comment-out", type=Path, default=None)

    audit_p = sub.add_parser("audit", help="Scan all policy documents against downstream docs.")
    audit_p.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    audit_p.add_argument("--config", type=Path, default=Path("ripple.yaml"))
    audit_p.add_argument("--out", type=Path, default=Path("findings.json"))
    audit_p.add_argument("--draft-patches", action="store_true", help="Draft minimal edits for each finding.")

    args = parser.parse_args(argv)
    if args.command == "check":
        cfg = load_risk_config(args.config)
        files = args.files if args.files is not None else _changed_files_from_git(args.base)
        findings = check_changed_files(docs_root=args.docs_root, changed_files=files, config=cfg)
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

        findings = run_full_audit(docs_root=args.docs_root, config_path=args.config)
        if args.draft_patches:
            from ripple.patch import attach_proposed_edits

            findings = attach_proposed_edits(findings, docs_root=args.docs_root)
        args.out.write_text(
            json.dumps([f.model_dump() for f in findings], indent=2),
            encoding="utf-8",
        )
        print(f"Ripple audit complete: {len(findings)} finding(s) written to {args.out}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
