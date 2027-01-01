"""FastAPI server for the Ripple Policy Impact Checker web UI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ripple.cli import check_policy_edit
from ripple.llm import LLMClient
from ripple.review import (
    backup_policy_once,
    deduplicate_findings,
    restore_backed_up_policies,
)

STATIC_DIR = Path(__file__).resolve().parent


class CheckRequest(BaseModel):
    """Payload for POST /api/check."""

    name: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)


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
    llm_factory: Any = None,
) -> FastAPI:
    """Create the FastAPI app wired to Ripple's existing engine and backup helpers."""
    resolved_docs = docs_root or Path(os.getenv("RIPPLE_DOCS_ROOT", "data/docs"))
    resolved_cfg = config_path or Path(os.getenv("RIPPLE_CONFIG_PATH", "ripple.yaml"))
    resolved_db = db_path or Path(os.getenv("RIPPLE_DB_PATH", "ripple.db"))
    resolved_backup = backup_dir or Path(os.getenv("RIPPLE_BACKUP_DIR", ".ripple_backups"))

    app = FastAPI(title="Ripple Policy Impact Checker")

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
        affected: list[dict[str, Any]] = []
        manual: list[dict[str, Any]] = []

        for f in deduped:
            is_manual = f.reason.startswith("Check manually") or not f.proposed_edit
            item = {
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

    @app.post("/api/restore")
    def restore_policies(req: RestoreRequest) -> dict[str, Any]:
        allowed = _get_allowed_policies(resolved_docs)
        _, policy_path = _resolve_policy_name(req.name, allowed)
        restored = restore_backed_up_policies(
            docs_root=resolved_docs,
            backup_dir=resolved_backup,
        )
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
