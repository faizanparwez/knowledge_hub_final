"""Additional Day 37 checks: authorization, case separation, and persistence."""
import sqlite3
import pytest
from fastapi.testclient import TestClient
from knowledgehub.api import app as api_module
from knowledgehub.workflows import review


def test_unauthenticated_claim_listing():
    client = TestClient(api_module.app)
    assert client.get('/claims').status_code == 401


def test_reviewer_cannot_submit_claim(monkeypatch):
    monkeypatch.setattr(api_module, 'get_current_user', lambda: {'user_id': 'reviewer_001', 'role': 'claims_reviewer'})
    # Direct endpoint invocation avoids environment-specific API keys.
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        api_module.submit_claim_for_review('CLM-1001', user={'user_id': 'reviewer_001', 'role': 'claims_reviewer'})
    assert exc.value.status_code == 403


def test_officer_cannot_make_review_decision():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        api_module.submit_review_decision('not-a-review', review.Decision(decision='approve'), user={'user_id': 'officer_001', 'role': 'claims_officer'})
    assert exc.value.status_code == 403


def test_audit_persists_across_database_connections(tmp_path, monkeypatch):
    db = tmp_path / 'review.sqlite'
    conn = sqlite3.connect(db, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    monkeypatch.setattr(review, 'CONN', conn)
    review.init_db()
    with conn:
        review._audit('r1', 'CLM-1001', 'officer_001', None, 'pending_review', 'submit', None)
        review._audit('r2', 'CLM-1002', 'officer_001', None, 'pending_review', 'submit', None)
    conn.close()
    reopened = sqlite3.connect(db, check_same_thread=False)
    reopened.row_factory = sqlite3.Row
    monkeypatch.setattr(review, 'CONN', reopened)
    try:
        first = review.case_audit('CLM-1001')
        second = review.case_audit('CLM-1002')
        assert len(first) == len(second) == 1
        assert first[0]['review_id'] == 'r1'
        assert second[0]['review_id'] == 'r2'
    finally:
        reopened.close()
