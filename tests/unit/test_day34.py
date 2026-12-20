"""Day 34 acceptance checks. Run: pytest -q tests/test_day34_acceptance.py"""
import importlib
import pytest

from knowledgehub.security.filters import build_filters, metadata_matches
from knowledgehub.conversation.memory import add_message, clear_history, get_history


def test_access_matrix():
    levels = ["shared", "claims_officer", "claims_reviewer"]
    officer = build_filters("claims_officer")
    reviewer = build_filters("claims_reviewer")
    assert [x for x in levels if metadata_matches({"access_level": x}, officer)] == ["shared", "claims_officer"]
    assert [x for x in levels if metadata_matches({"access_level": x}, reviewer)] == levels


@pytest.mark.parametrize("role", [None, "", "admin", "unknown"])
def test_unknown_role_denied(role):
    with pytest.raises(PermissionError):
        build_filters(role)


def test_metadata_constraints():
    f = build_filters("claims_officer", source_types=["policy"], department="motor_claims", version="1.0", effective_date="2026-12-11")
    m = {"access_level": "shared", "source_type": "policy", "department": "motor_claims", "version": "1.0", "effective_date": "2026-01-01"}
    assert metadata_matches(m, f)
    assert not metadata_matches({**m, "department": "other"}, f)
    assert not metadata_matches({**m, "effective_date": "2027-01-01"}, f)
    assert not metadata_matches({**m, "access_level": "claims_reviewer"}, f)


def test_memory_isolation():
    for user, session in [("A", "s1"), ("B", "s1"), ("A", "s2")]:
        clear_history(user, session)
    add_message("A", "s1", "user", "private marker")
    assert get_history("B", "s1") == []
    assert get_history("A", "s2") == []
    assert get_history("A", "s1")[0]["content"] == "private marker"


def test_api_session_ownership(monkeypatch):
    # Configure distinct server-side development identities BEFORE importing app.
    monkeypatch.setenv("OFFICER_API_KEY", "local-test-officer-secret")
    monkeypatch.setenv("REVIEWER_API_KEY", "local-test-reviewer-secret")
    import knowledgehub.api.app as app_module
    app_module = importlib.reload(app_module)
    from fastapi.testclient import TestClient

    seen = []
    def fake_answer_question(**kwargs):
        seen.append(kwargs)
        return {"answer": "stubbed", "citations": [], "retrieved_chunks": [], "abstained": False,
                "applied_filters": {"access_levels": ["shared"]}, "rewritten_query": kwargs["question"]}
    monkeypatch.setattr(app_module, "answer_question", fake_answer_question)
    client = TestClient(app_module.app)
    officer = {"X-API-Key": "local-test-officer-secret"}
    reviewer = {"X-API-Key": "local-test-reviewer-secret"}
    assert client.post("/knowledge/session").status_code == 401
    a = client.post("/knowledge/session", headers=officer)
    b = client.post("/knowledge/session", headers=reviewer)
    assert a.status_code == b.status_code == 200
    sid_a, sid_b = a.json()["session_id"], b.json()["session_id"]
    body = {"question": "What about theft?", "top_k": 5}
    def query(headers, sid):
        return client.post("/knowledge/query", params={"session_id": sid}, json=body, headers=headers)
    assert query(officer, sid_a).status_code == 200
    assert query(reviewer, sid_b).status_code == 200
    assert query(reviewer, sid_a).status_code == 403
    assert query(officer, sid_b).status_code == 403
    assert query(officer, "not-a-session").status_code == 403
    assert len(seen) == 2  # Denied calls never reach the answer service.
    assert seen[0]["user_id"] == "officer_001" and seen[0]["role"] == "claims_officer"
    assert seen[1]["user_id"] == "reviewer_001" and seen[1]["role"] == "claims_reviewer"


def test_restricted_retrieval_live():
    # Integration test: requires indexed Chroma corpus and embedding configuration.
    from knowledgehub.retrieval.hybrid import hybrid_retrieve
    q = "What happened in historical theft claim HIST-004?"
    officer = hybrid_retrieve(q, filters=build_filters("claims_officer", source_types=["historical_claim"]), top_k=8)
    reviewer = hybrid_retrieve(q, filters=build_filters("claims_reviewer", source_types=["historical_claim"]), top_k=8)
    assert not officer
    assert reviewer
    assert all(d.metadata["access_level"] == "claims_reviewer" for d in reviewer)
