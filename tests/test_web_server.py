"""Tests for the FastAPI web server and API endpoints using temporary copies."""

import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from ripple.llm import LLMClient
from ripple.schema import Claim
from ripple.store import ClaimStore
from web.server import create_app


def _make_test_env(tmp_path: Path, payload: str = "[]") -> tuple[TestClient, Path]:
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    db_path = tmp_path / "ripple.db"
    backup_dir = tmp_path / ".ripple_backups"

    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="d-rate-1",
                subject="api_rate_limit",
                attribute="rate",
                value="60",
                unit="req/min",
                scope="Standard",
                file="marketing/faq.md",
                line=9,
                quote="Standard workspaces support 60 API calls a minute per token.",
            ),
            Claim(
                id="d-rate-2",
                subject="api_rate_limit",
                attribute="rate",
                value="60",
                unit="req/min",
                scope="Standard",
                file="support/api-quickstart.md",
                line=5,
                quote="- **Rate Limit:** Standard workspaces can send up to 60 requests per minute per token.",
            ),
            Claim(
                id="d-rate-manual",
                subject="api_rate_limit",
                attribute="rate",
                value="varies",
                unit="",
                scope="Standard",
                file="support/data-import-guide.md",
                line=5,
                quote="- Upload CSV or JSON files containing up to 10,000 tickets per batch.",
            ),
        ]
    )

    def llm_factory() -> LLMClient:
        return LLMClient(
            provider="mock",
            model="mock-v1",
            cache_path=tmp_path / "cache.db",
            transport=lambda _s, _u: payload,
        )

    app = create_app(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=db_path,
        backup_dir=backup_dir,
        llm_factory=llm_factory,
    )
    return TestClient(app), temp_docs


def test_list_and_get_policies_and_reject_traversal(tmp_path: Path) -> None:
    """GET /api/policies and /api/policies/{name} work and reject unknown/path names."""
    client, _ = _make_test_env(tmp_path)

    resp = client.get("/")
    assert resp.status_code == 200
    assert "Ripple" in resp.text

    list_resp = client.get("/api/policies")
    assert list_resp.status_code == 200
    policies = list_resp.json()
    assert len(policies) >= 1
    assert all("name" in p and "title" in p for p in policies)

    get_resp = client.get("/api/policies/api-rate-limits.md")
    assert get_resp.status_code == 200
    assert "text" in get_resp.json()

    assert client.get("/api/policies/..%2F..%2F.env").status_code == 404
    assert client.get("/api/policies/nonexistent.md").status_code == 404


def test_check_and_restore_endpoints(tmp_path: Path) -> None:
    """POST /api/check returns affected & manual items and POST /api/restore resets first backup."""
    payload = json.dumps(
        [
            {
                "subject": "api_rate_limit",
                "attribute": "rate",
                "value": "20",
                "unit": "req/min",
                "scope": "Standard",
                "conditions": "",
                "line": 6,
                "quote": "- Standard workspaces are limited to **20 requests per minute** per API token.",
            }
        ]
    )
    client, temp_docs = _make_test_env(tmp_path, payload=payload)

    policy_file = temp_docs / "policies" / "api-rate-limits.md"
    original = (
        "# KiteDesk API and Webhook Rate Limits\n\n"
        "Effective Date: 2026-01-01\n\n"
        "## REST API Limits\n"
        "- Standard workspaces are limited to **60 requests per minute** per API token.\n"
        "- Enterprise workspaces receive **600 requests per minute** per API token.\n"
    )
    policy_file.write_text(original, encoding="utf-8")
    edited = original.replace("60 requests per minute", "20 requests per minute")

    faq_before = (temp_docs / "marketing" / "faq.md").read_text(encoding="utf-8")

    check_resp = client.post(
        "/api/check",
        json={"name": "api-rate-limits.md", "text": edited},
    )
    assert check_resp.status_code == 200
    body = check_resp.json()
    assert len(body["affected"]) == 2
    assert {a["file"] for a in body["affected"]} == {"marketing/faq.md", "support/api-quickstart.md"}
    assert all(a["suggested"] is not None for a in body["affected"])
    assert len(body["manual"]) == 1
    assert body["manual"][0]["suggested"] is None
    # Non-policy docs are never modified
    assert (temp_docs / "marketing" / "faq.md").read_text(encoding="utf-8") == faq_before

    # Second edit, then restore -> must return original text
    edited2 = edited.replace("20 requests per minute", "10 requests per minute")
    client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited2})

    restore_resp = client.post("/api/restore", json={"name": "api-rate-limits.md"})
    assert restore_resp.status_code == 200
    assert restore_resp.json()["text"] == original
    assert (temp_docs / "policies" / "api-rate-limits.md").read_text(encoding="utf-8") == original


def test_check_returns_error_when_unindexed(tmp_path: Path) -> None:
    """POST /api/check returns HTTP 400 when downstream docs are not indexed."""
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    empty_db = tmp_path / "empty.db"
    ClaimStore(empty_db)

    app = create_app(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=empty_db,
        backup_dir=tmp_path / ".ripple_backups",
    )
    client = TestClient(app)
    resp = client.post(
        "/api/check",
        json={"name": "refund-policy.md", "text": "Changed 7 days"},
    )
    assert resp.status_code == 400
    assert "not been indexed" in resp.json()["detail"]
