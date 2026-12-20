"""Day 37 review regression tests. Run from project root with PYTHONPATH=src."""
import json
import sqlite3
import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from knowledgehub.workflows import review
from knowledgehub.workflows.specialists import supervise_specialists


@pytest.fixture
def isolated_review(tmp_path, monkeypatch):
    conn = sqlite3.connect(str(tmp_path / 'review.sqlite'), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    monkeypatch.setattr(review, 'CONN', conn)
    monkeypatch.setattr(review, 'GRAPH', review.make_graph())
    review.init_db()
    monkeypatch.setattr(review, 'run_assessment', lambda claim_id, **kwargs: {
        'claim_id': claim_id, 'status': 'needs_information',
        'recommendation': 'needs_information', 'citations': ['chunk-1'],
        'missing_information': ['repair_photos'],
    })
    yield review
    conn.close()


def test_specialists_preserve_tool_results():
    coverage = {'coverage_result': 'needs_review', 'applicable_clause_ids': ['POL-001']}
    estimate = {'amount': 5000}
    result = supervise_specialists({
        'claim': {'claim_id': 'CLM-1001'}, 'policy_result': coverage,
        'estimate': estimate, 'missing_information': ['repair_photos'],
        'retrieved_evidence': [
            {'source_type': 'policy', 'chunk_id': 'p1', 'document_id': 'POL-001'},
            {'source_type': 'sop', 'chunk_id': 's1', 'document_id': 'SOP-001'},
        ],
    })['specialist_findings']
    assert result['authoritative_coverage'] == coverage
    assert result['authoritative_estimate'] == estimate
    assert result['recommendation'] == 'needs_information'
    assert {c['chunk_id'] for c in result['citations']} == {'p1', 's1'}


@pytest.mark.parametrize('payload,expected', [
    ({'decision': 'approve'}, 'approved_for_progression'),
    ({'decision': 'override', 'reason': 'Verified exclusion', 'new_recommendation': 'needs_review'}, 'overridden'),
    ({'decision': 'request_more_information', 'missing_items': ['repair_photos']}, 'open_awaiting_information'),
])
def test_review_pause_resume_and_audit(isolated_review, payload, expected):
    r = isolated_review
    submitted = r.submit_for_review('CLM-1001', 'officer_001')
    row = r.CONN.execute('SELECT * FROM reviews WHERE review_id=?', (submitted['review_id'],)).fetchone()
    snapshot = r.GRAPH.get_state({'configurable': {'thread_id': row['thread_id']}})
    assert snapshot.next, 'LangGraph must be paused at interrupt'
    result = r.decide(submitted['review_id'], 'reviewer_001', r.Decision(**payload))
    assert result['status'] == expected
    assert result['original_recommendation'] == 'needs_information'
    assert result['final_recommendation'] == payload.get('new_recommendation', 'needs_information')
    assert not r.GRAPH.get_state({'configurable': {'thread_id': row['thread_id']}}).next
    audit = r.case_audit('CLM-1001')
    assert [event['decision'] for event in audit] == ['submit', payload['decision']]
    assert audit[-1]['actor_id'] == 'reviewer_001'
    assert audit[-1]['old_status'] == 'pending_review'
    with pytest.raises(ValueError, match='already decided'):
        r.decide(submitted['review_id'], 'reviewer_001', r.Decision(**payload))


def test_override_requires_reason_and_new_recommendation():
    with pytest.raises(ValueError):
        review.Decision(decision='override', new_recommendation='needs_review')
    with pytest.raises(ValueError):
        review.Decision(decision='override', reason='Because')


def test_information_request_requires_missing_items():
    with pytest.raises(ValueError):
        review.Decision(decision='request_more_information')


def test_audit_is_case_isolated(isolated_review):
    r = isolated_review
    first = r.submit_for_review('CLM-1001', 'officer_001')
    second = r.submit_for_review('CLM-1002', 'officer_001')
    assert first['review_id'] != second['review_id']
    assert len(r.case_audit('CLM-1001')) == 1
    assert len(r.case_audit('CLM-1002')) == 1
    assert r.case_audit('CLM-UNKNOWN') == []
