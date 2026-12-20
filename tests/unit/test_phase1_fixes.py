"""Regression tests for Phase 1 backend & UI-contract fixes."""
import sqlite3
import pytest
from fastapi.testclient import TestClient

from knowledgehub.claims.coverage import lookup_policy_coverage
from knowledgehub.claims.estimation import calculate_repair_estimate
from knowledgehub.workflows import claim_assessment as ca
from knowledgehub.workflows import review, specialists


def test_coverage_includes_policy_context():
    res = lookup_policy_coverage("POLICY-5004", "2026-10-18", "front_bumper")
    assert res["ok"] is True
    assert res["policy_type"] == "comprehensive"
    assert res["insured_declared_value"] == 580000
    assert res["deductible_inr"] == 2000
    assert res["effective_date"] == "2026-01-01"
    assert res["expiry_date"] == "2026-12-31"


def test_estimation_basis_for_theft_and_fire():
    theft = calculate_repair_estimate("theft", "hatchback", "major")
    fire = calculate_repair_estimate("fire_damage", "SUV", "major")
    bumper = calculate_repair_estimate("front_bumper", "hatchback", "moderate")
    assert theft["estimate_basis"] == "total_loss_valuation_required"
    assert fire["estimate_basis"] == "inspection_allowance_only"
    assert bumper["estimate_basis"] == "rate_card_repair_estimate"


def test_specialists_fallback_reports_reason(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    res = specialists.policy_specialist(
        {"claim_id": "CLM-1001"},
        [{"source_type": "policy", "chunk_id": "POL-001-chunk-0", "document_id": "POL-001", "text": "sample"}],
        {"applicable_clause_ids": ["POL-001"], "exclusions_checked": ["policy_exclusions"], "explanation": "ok"},
    )
    assert res.mode == "fallback"
    assert res.fallback_reason == "missing_api_key"


def test_prepare_assessment_separates_system_gaps_and_compares_estimate():
    state = {
        "claim_id": "CLM-1004",
        "claim": {
            "claim_id": "CLM-1004",
            "policy_number": "POLICY-5004",
            "damage_type": "front_bumper",
            "estimated_damage_amount": 42000,
        },
        "policy_result": {
            "ok": True,
            "policy_active_on_date": True,
            "coverage_result": "needs_review",
            "insured_declared_value": 580000,
            "deductible_inr": 2000,
            "explanation": "Potential own-damage cover.",
        },
        "retrieved_evidence": [],
        "estimate": {
            "ok": True,
            "total": 29500.0,
            "estimate_basis": "rate_card_repair_estimate",
        },
        "missing_information": ["authoritative_policy_evidence", "police_report_if_required"],
        "specialist_findings": {
            "policy": {"mode": "fallback", "fallback_reason": "no_accessible_passages"},
            "evidence": {"mode": "fallback", "fallback_reason": "no_accessible_passages"},
        },
        "status": "needs_information",
    }
    report = ca.prepare_assessment(state)["preliminary_report"]
    assert report["system_gaps"] == ["authoritative_policy_evidence"]
    assert report["missing_documents"] == ["police_report_if_required"]
    assert report["estimate_comparison"]["variance_flag"] == "high_variance_review_sop_004"
    assert report["estimate_comparison"]["difference_inr"] == 12500.0


def test_review_reuses_cached_assessment_and_returns_report(tmp_path, monkeypatch):
    conn = sqlite3.connect(str(tmp_path / "review.sqlite"), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    monkeypatch.setattr(review, "CONN", conn)
    monkeypatch.setattr(review, "GRAPH", review.make_graph())
    review.init_db()

    cached = {
        "claim_id": "CLM-1004",
        "execution_id": "exec-123",
        "status": "needs_information",
        "recommendation": "needs_information",
        "citations": ["POL-001-chunk-0"],
        "summary": "Cached summary",
    }
    called = {"count": 0}
    monkeypatch.setattr(review, "get_cached_assessment", lambda **kwargs: cached if kwargs["execution_id"] == "exec-123" else None)

    def fail_if_called(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("Should reuse cached assessment instead of re-running")

    monkeypatch.setattr(review, "run_assessment", fail_if_called)

    try:
        submitted = review.submit_for_review("CLM-1004", "officer_001", execution_id="exec-123")
        assert called["count"] == 0
        items = review.list_reviews(status="pending_review")
        assert len(items) == 1
        assert items[0]["review_id"] == submitted["review_id"]
        assert items[0]["preliminary_report"]["summary"] == "Cached summary"
    finally:
        conn.close()


def test_health_and_claim_validation(monkeypatch):
    import importlib
    monkeypatch.setenv("OFFICER_API_KEY", "test-officer-key")
    monkeypatch.setenv("REVIEWER_API_KEY", "test-reviewer-key")
    import knowledgehub.api.app as api_module
    api_module = importlib.reload(api_module)
    client = TestClient(api_module.app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["claims_count"] == 10

    officer_headers = {"X-API-Key": "test-officer-key"}
    assert client.get("/me", headers=officer_headers).json()["role"] == "claims_officer"
    assert client.get("/claims/INVALID", headers=officer_headers).status_code == 422
    assert client.post("/claims/INVALID/submit-for-review", headers=officer_headers).status_code == 422
    assert client.get("/cases/INVALID/audit", headers=officer_headers).status_code == 422
    assert client.get("/policies", headers=officer_headers).status_code == 200
