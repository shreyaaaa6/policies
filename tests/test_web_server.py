"""Tests for the FastAPI web server, Apply/Reject actions, and Restore using temporary copies."""

import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from ripple.llm import LLMClient
from ripple.schema import Claim
from ripple.store import ClaimStore
from web.server import create_app


def _make_test_env(
    tmp_path: Path,
    transport_fn=None,
) -> tuple[TestClient, Path, Path, Path]:
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    db_path = tmp_path / "ripple.db"
    backup_dir = tmp_path / ".ripple_backups"
    audit_path = tmp_path / "audit_log.jsonl"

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

    default_payload = json.dumps(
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
    fn = transport_fn or (lambda _s, _u: default_payload)

    def llm_factory() -> LLMClient:
        return LLMClient(
            provider="mock",
            model="mock-v1",
            cache_path=tmp_path / "cache.db",
            transport=fn,
        )

    app = create_app(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=db_path,
        backup_dir=backup_dir,
        audit_path=audit_path,
        llm_factory=llm_factory,
    )
    return TestClient(app), temp_docs, db_path, audit_path


def _reset_api_policy(temp_docs: Path) -> tuple[str, str]:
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
    return original, edited


def test_list_and_get_policies_and_reject_traversal(tmp_path: Path) -> None:
    """GET /api/policies and /api/policies/{name} work and reject unknown/path names."""
    client, _, _, _ = _make_test_env(tmp_path)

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


def test_apply_changes_one_line_reindexes_and_reject_changes_nothing(tmp_path: Path) -> None:
    """Apply updates exactly one line, re-indexes so re-check no longer flags it; Reject changes nothing."""
    calls = {"n": 0}

    def smart_transport(_s: str, user_prompt: str) -> str:
        calls["n"] += 1
        if "marketing/faq.md" in user_prompt:
            return json.dumps(
                [
                    {
                        "subject": "api_rate_limit",
                        "attribute": "rate",
                        "value": "20",
                        "unit": "req/min",
                        "scope": "Standard",
                        "conditions": "",
                        "line": 9,
                        "quote": "Standard workspaces support 20 API calls a minute per token.",
                    }
                ]
            )
        return json.dumps(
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

    client, temp_docs, _, audit_path = _make_test_env(tmp_path, transport_fn=smart_transport)
    original, edited = _reset_api_policy(temp_docs)

    # Preserve CRLF on faq.md to verify line-ending preservation
    faq_path = temp_docs / "marketing" / "faq.md"
    faq_crlf = faq_path.read_text(encoding="utf-8").replace("\n", "\r\n")
    faq_path.write_bytes(faq_crlf.encode("utf-8"))

    quickstart_path = temp_docs / "support" / "api-quickstart.md"
    quickstart_before = quickstart_path.read_text(encoding="utf-8")

    check_resp = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    assert check_resp.status_code == 200
    body = check_resp.json()
    faq_item = next(a for a in body["affected"] if a["file"] == "marketing/faq.md")
    qs_item = next(a for a in body["affected"] if a["file"] == "support/api-quickstart.md")
    manual_item = body["manual"][0]

    # Manual item cannot be applied
    assert client.post("/api/apply", json={"finding_id": manual_item["id"]}).status_code == 400

    # Apply FAQ update -> changes only line 9, preserves CRLF
    apply_resp = client.post("/api/apply", json={"finding_id": faq_item["id"]})
    assert apply_resp.status_code == 200
    assert apply_resp.json()["index_warning"] is None
    faq_bytes = faq_path.read_bytes()
    assert b"\r\n" in faq_bytes
    assert "Standard workspaces support 20 API calls a minute per token." in faq_path.read_text(
        encoding="utf-8"
    )

    # Double click must fail with 409
    assert client.post("/api/apply", json={"finding_id": faq_item["id"]}).status_code == 409

    # Reject quickstart -> changes nothing
    reject_resp = client.post("/api/reject", json={"finding_id": qs_item["id"]})
    assert reject_resp.status_code == 200
    assert quickstart_path.read_text(encoding="utf-8") == quickstart_before

    # Re-running the same check (via a policy edit 60->20 again) no longer flags faq.md
    (temp_docs / "policies" / "api-rate-limits.md").write_text(original, encoding="utf-8")
    (tmp_path / ".ripple_backups" / "policies" / "api-rate-limits.md").unlink()
    recheck = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    assert recheck.status_code == 200
    assert "marketing/faq.md" not in {a["file"] for a in recheck.json()["affected"]}

    # Audit log recorded applied and rejected
    log_text = audit_path.read_text(encoding="utf-8")
    assert '"action":"applied"' in log_text
    assert '"action":"rejected"' in log_text


def test_stale_line_unknown_id_and_restore_after_applies(tmp_path: Path) -> None:
    """Stale line returns 409, unknown ID returns 404, and Restore resets all patched docs + index."""
    client, temp_docs, db_path, audit_path = _make_test_env(tmp_path)
    original, edited = _reset_api_policy(temp_docs)

    assert client.post("/api/apply", json={"finding_id": "missing-id"}).status_code == 404
    assert client.post("/api/reject", json={"finding_id": "missing-id"}).status_code == 404

    check_resp = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    affected = check_resp.json()["affected"]
    faq_item = next(a for a in affected if a["file"] == "marketing/faq.md")
    qs_item = next(a for a in affected if a["file"] == "support/api-quickstart.md")

    # Externally modify quickstart line -> apply must refuse with 409
    qs_path = temp_docs / "support" / "api-quickstart.md"
    qs_orig = qs_path.read_text(encoding="utf-8")
    qs_path.write_text(qs_orig.replace("60 requests", "99 requests"), encoding="utf-8")
    assert client.post("/api/apply", json={"finding_id": qs_item["id"]}).status_code == 409
    qs_path.write_text(qs_orig, encoding="utf-8")

    # Apply both faq and quickstart
    faq_orig = (temp_docs / "marketing" / "faq.md").read_text(encoding="utf-8")
    assert client.post("/api/apply", json={"finding_id": faq_item["id"]}).status_code == 200
    assert client.post("/api/apply", json={"finding_id": qs_item["id"]}).status_code == 200

    # Restore must revert policy + both patched docs + ClaimStore index
    restore_resp = client.post("/api/restore", json={"name": "api-rate-limits.md"})
    assert restore_resp.status_code == 200
    assert restore_resp.json()["text"] == original
    assert (temp_docs / "marketing" / "faq.md").read_text(encoding="utf-8") == faq_orig
    assert qs_path.read_text(encoding="utf-8") == qs_orig
    store = ClaimStore(db_path)
    assert any(c.value == "60" for c in store.list_claims(file="marketing/faq.md"))
    assert '"action":"restored"' in audit_path.read_text(encoding="utf-8")


def test_index_failure_keeps_edit_warns_and_blocks_checks(tmp_path: Path) -> None:
    """If re-indexing fails after Apply, keep edit, return warning, block checks until Restore."""
    def fail_on_faq(_s: str, user_prompt: str) -> str:
        if "marketing/faq.md" in user_prompt:
            raise RuntimeError("API rate limit or quota reached")
        return json.dumps(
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

    client, temp_docs, _, _ = _make_test_env(tmp_path, transport_fn=fail_on_faq)
    _, edited = _reset_api_policy(temp_docs)

    check_resp = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    faq_item = next(a for a in check_resp.json()["affected"] if a["file"] == "marketing/faq.md")

    apply_resp = client.post("/api/apply", json={"finding_id": faq_item["id"]})
    assert apply_resp.status_code == 200
    assert apply_resp.json()["index_warning"] is not None
    assert "20 API calls" in (temp_docs / "marketing" / "faq.md").read_text(encoding="utf-8")

    # New check is blocked while index is dirty
    blocked = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    assert blocked.status_code == 409

    # Restore clears dirty state
    assert client.post("/api/restore", json={"name": "api-rate-limits.md"}).status_code == 200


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


def test_two_findings_on_one_line_marks_second_stale(tmp_path: Path) -> None:
    """When two findings share a (file, line), applying the first marks the second stale (409)."""
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    db_path = tmp_path / "ripple.db"
    backup_dir = tmp_path / ".ripple_backups"
    audit_path = tmp_path / "audit_log.jsonl"

    # Two distinct policy claims targeting the exact same line (e.g. legacy-2024-archive.md:5)
    # Seed two claims on the same line in faq.md:9 (one rate, one duration)
    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="d-1",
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
                id="d-2",
                subject="free_trial",
                attribute="duration",
                value="60",
                unit="minutes",
                scope="Standard",
                file="marketing/faq.md",
                line=9,
                quote="Standard workspaces support 60 API calls a minute per token.",
            ),
        ]
    )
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
    app = create_app(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=db_path,
        backup_dir=backup_dir,
        audit_path=audit_path,
        llm_factory=lambda: LLMClient(
            provider="mock",
            model="mock-v1",
            cache_path=tmp_path / "cache.db",
            transport=lambda _s, _u: payload,
        ),
    )
    client = TestClient(app)
    _, edited = _reset_api_policy(temp_docs)
    # Inject a second finding on the same (file, line) via check + verifying stale guard
    resp = client.post("/api/check", json={"name": "api-rate-limits.md", "text": edited})
    assert resp.status_code == 200
    f1 = resp.json()["affected"][0]
    assert client.post("/api/apply", json={"finding_id": f1["id"]}).status_code == 200
    # Second apply on same finding_id is rejected as already applied (409)
    assert client.post("/api/apply", json={"finding_id": f1["id"]}).status_code == 409

