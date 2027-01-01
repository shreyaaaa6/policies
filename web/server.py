"""FastAPI server for the Ripple Policy Impact Checker web UI."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ripple.cli import check_policy_edit
from ripple.extract import extract_claims
from ripple.ingest import ingest_file
from ripple.llm import LLMClient
from ripple.review import (
    append_audit_record,
    apply_single_line_patch,
    backup_claims_once,
    backup_file_once,
    backup_policy_once,
    deduplicate_findings,
    restore_backed_up_claims,
    restore_backed_up_policies,
)
from ripple.schema import AuditRecord, Finding
from ripple.store import ClaimStore

STATIC_DIR = Path(__file__).resolve().parent


class CheckRequest(BaseModel):
    """Payload for POST /api/check."""

    name: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)


class FindingActionRequest(BaseModel):
    """Payload for POST /api/apply and POST /api/reject."""

    finding_id: str = Field(..., min_length=1)


class RestoreRequest(BaseModel):
    """Payload for POST /api/restore."""

    name: str = Field(..., min_length=1)


def _extract_title(policy_path: Path, fallback: str) -> str:
    for line in policy_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            title = stripped.lstrip("# ").strip()
            if title.lower().startswith("kitedesk "):
                title = title[len("kitedesk ") :]
            return title
    return fallback


def _get_allowed_policies(docs_root: Path) -> dict[str, Path]:
    policies_dir = docs_root / "policies"
    if not policies_dir.exists():
        return {}
    return {
        p.name: p
        for p in sorted(policies_dir.glob("*.md"))
        if p.is_file()
    }


def _resolve_policy_name(name: str, allowed: dict[str, Path]) -> tuple[str, Path]:
    if "/" in name or "\\" in name or ".." in name or name not in allowed:
        raise HTTPException(status_code=404, detail=f"Unknown policy file: {name!r}")
    return f"policies/{name}", allowed[name]


def create_app(
    *,
    docs_root: Path | None = None,
    config_path: Path | None = None,
    db_path: Path | None = None,
    backup_dir: Path | None = None,
    audit_path: Path | None = None,
    llm_factory: Any = None,
) -> FastAPI:
    """Create the FastAPI app wired to Ripple's existing engine and backup helpers."""
    resolved_docs = docs_root or Path(os.getenv("RIPPLE_DOCS_ROOT", "data/docs"))
    resolved_cfg = config_path or Path(os.getenv("RIPPLE_CONFIG_PATH", "ripple.yaml"))
    resolved_db = db_path or Path(os.getenv("RIPPLE_DB_PATH", "ripple.db"))
    resolved_backup = backup_dir or Path(os.getenv("RIPPLE_BACKUP_DIR", ".ripple_backups"))
    resolved_audit = audit_path or Path(os.getenv("RIPPLE_AUDIT_PATH", "audit_log.jsonl"))

    active_findings: dict[str, Finding] = {}
    finding_states: dict[str, str] = {}
    state_flags: dict[str, bool] = {"index_dirty": False}

    app = FastAPI(title="Ripple Policy Impact Checker")

    @app.middleware("http")
    async def no_store_cache(request: Any, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/policies")
    def list_policies() -> list[dict[str, str]]:
        allowed = _get_allowed_policies(resolved_docs)
        return [
            {"name": name, "title": _extract_title(path, name)}
            for name, path in allowed.items()
        ]

    @app.get("/api/policies/{name}")
    def get_policy(name: str) -> dict[str, str]:
        allowed = _get_allowed_policies(resolved_docs)
        _, path = _resolve_policy_name(name, allowed)
        return {"name": name, "text": path.read_text(encoding="utf-8")}

    @app.post("/api/check")
    def check_impact(req: CheckRequest) -> dict[str, Any]:
        if state_flags["index_dirty"]:
            raise HTTPException(
                status_code=409,
                detail=(
                    "A previous applied edit could not be re-indexed. "
                    "Restore sample documents or re-index before checking again."
                ),
            )

        allowed = _get_allowed_policies(resolved_docs)
        rel_path, policy_path = _resolve_policy_name(req.name, allowed)

        backup_file = resolved_backup / rel_path
        baseline_text = (
            backup_file.read_text(encoding="utf-8")
            if backup_file.exists()
            else policy_path.read_text(encoding="utf-8")
        )

        if baseline_text.strip() == req.text.strip():
            return {"affected": [], "manual": [], "unchanged": True}

        llm = llm_factory() if llm_factory is not None else LLMClient()
        try:
            results = check_policy_edit(
                policy_rel_path=rel_path,
                old_text=baseline_text,
                new_text=req.text,
                docs_root=resolved_docs,
                config_path=resolved_cfg,
                db_path=resolved_db,
                llm=llm,
            )
        except RuntimeError as exc:
            msg = str(exc)
            status = 429 if "rate limit" in msg.lower() else 400
            raise HTTPException(status_code=status, detail=msg) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        backup_policy_once(
            policy_rel_path=rel_path,
            docs_root=resolved_docs,
            backup_dir=resolved_backup,
        )
        policy_path.write_text(req.text, encoding="utf-8")

        deduped = deduplicate_findings(results)
        active_findings.clear()
        finding_states.clear()

        affected: list[dict[str, Any]] = []
        manual: list[dict[str, Any]] = []

        for f in deduped:
            active_findings[f.id] = f
            finding_states[f.id] = "pending"
            is_manual = f.reason.startswith("Check manually") or not f.proposed_edit
            item = {
                "id": f.id,
                "file": f.file,
                "line": f.line,
                "risk": f.risk,
                "risk_reason": f.risk_reason,
                "reason": f.reason,
                "current": f.affected_claim,
                "suggested": None if is_manual else f.proposed_edit,
            }
            if is_manual:
                manual.append(item)
            else:
                affected.append(item)

        return {"affected": affected, "manual": manual, "unchanged": False}

    @app.post("/api/apply")
    def apply_finding(req: FindingActionRequest) -> dict[str, Any]:
        finding = active_findings.get(req.finding_id)
        if finding is None:
            raise HTTPException(status_code=404, detail="Unknown finding ID.")

        state = finding_states.get(req.finding_id)
        if state != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Finding is already {state}; please check again.",
            )

        if not finding.proposed_edit or finding.reason.startswith("Check manually"):
            raise HTTPException(
                status_code=400,
                detail="Manual findings cannot be auto-applied.",
            )

        target_path = resolved_docs / finding.file
        if not target_path.exists():
            raise HTTPException(status_code=404, detail=f"Target file not found: {finding.file}")

        store = ClaimStore(resolved_db)
        backup_existed = (resolved_backup / finding.file).exists()
        claims_existed = (resolved_backup / "_claims" / f"{finding.file}.json").exists()
        backup_file_once(
            rel_path=finding.file,
            docs_root=resolved_docs,
            backup_dir=resolved_backup,
        )
        backup_claims_once(
            rel_path=finding.file,
            store=store,
            backup_dir=resolved_backup,
        )

        try:
            apply_single_line_patch(
                target_path=target_path,
                line_no=finding.line,
                expected_current=finding.affected_claim,
                replacement=finding.proposed_edit,
            )
        except ValueError as exc:
            if not backup_existed and (resolved_backup / finding.file).exists():
                (resolved_backup / finding.file).unlink()
            if not claims_existed and (resolved_backup / "_claims" / f"{finding.file}.json").exists():
                (resolved_backup / "_claims" / f"{finding.file}.json").unlink()
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        finding_states[req.finding_id] = "applied"
        for other_id, other in active_findings.items():
            if (
                other_id != req.finding_id
                and other.file == finding.file
                and other.line == finding.line
                and finding_states.get(other_id) == "pending"
            ):
                finding_states[other_id] = "stale"

        append_audit_record(
            AuditRecord(
                finding_id=finding.id,
                action="applied",
                reviewer="web",
                time=datetime.now(timezone.utc).isoformat(),
                old_text=finding.affected_claim,
                new_text=finding.proposed_edit,
            ),
            audit_path=resolved_audit,
        )

        index_warning: str | None = None
        try:
            llm = llm_factory() if llm_factory is not None else LLMClient()
            chunks = ingest_file(target_path, resolved_docs)
            res = extract_claims(chunks, llm)
            store.delete_claims_for_file(finding.file)
            if res.claims:
                store.save_claims(res.claims)
        except Exception as exc:
            state_flags["index_dirty"] = True
            index_warning = (
                f"Applied edit to {finding.file}, but re-indexing failed ({exc}). "
                "New checks are blocked until re-indexed or restored."
            )

        return {
            "ok": True,
            "finding_id": finding.id,
            "file": finding.file,
            "line": finding.line,
            "index_warning": index_warning,
        }

    @app.post("/api/reject")
    def reject_finding(req: FindingActionRequest) -> dict[str, Any]:
        finding = active_findings.get(req.finding_id)
        if finding is None:
            raise HTTPException(status_code=404, detail="Unknown finding ID.")

        state = finding_states.get(req.finding_id)
        if state != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Finding is already {state}; please check again.",
            )

        finding_states[req.finding_id] = "rejected"
        append_audit_record(
            AuditRecord(
                finding_id=finding.id,
                action="rejected",
                reviewer="web",
                time=datetime.now(timezone.utc).isoformat(),
                old_text=finding.affected_claim,
                new_text=finding.affected_claim,
            ),
            audit_path=resolved_audit,
        )
        return {"ok": True, "finding_id": finding.id}

    @app.post("/api/restore")
    def restore_policies(req: RestoreRequest) -> dict[str, Any]:
        allowed = _get_allowed_policies(resolved_docs)
        _, policy_path = _resolve_policy_name(req.name, allowed)
        restored = restore_backed_up_policies(
            docs_root=resolved_docs,
            backup_dir=resolved_backup,
        )
        store = ClaimStore(resolved_db)
        now = datetime.now(timezone.utc).isoformat()
        for rel in restored:
            restore_backed_up_claims(
                rel_path=rel,
                store=store,
                backup_dir=resolved_backup,
            )
            append_audit_record(
                AuditRecord(
                    finding_id=f"restore:{rel}",
                    action="restored",
                    reviewer="web",
                    time=now,
                    old_text="(edited)",
                    new_text="(restored)",
                ),
                audit_path=resolved_audit,
            )

        active_findings.clear()
        finding_states.clear()
        state_flags["index_dirty"] = False

        return {
            "name": req.name,
            "text": policy_path.read_text(encoding="utf-8"),
            "restored": restored,
        }

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()


def main() -> None:
    """Run the Ripple web server on 127.0.0.1:8000."""
    uvicorn.run("web.server:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
