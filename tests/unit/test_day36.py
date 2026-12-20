from knowledgehub.workflows import claim_assessment as w


def test_unknown_claim_exits_early(monkeypatch):
    monkeypatch.setattr(w, 'get_claim_details', lambda claim_id: {'ok': False, 'error_code': 'CLAIM_NOT_FOUND'})
    result = w.build_graph(None).invoke({'claim_id': 'CLM-9999', 'role': 'claims_officer', 'trace': []})
    assert result['status'] == 'error'
    assert [item['node'] for item in result['trace']] == ['load_claim']


def test_expired_policy_has_priority():
    state = {'policy_result': {'ok': True, 'policy_active_on_date': False}, 'retrieved_evidence': [], 'estimate': {'ok': False}}
    assert w.route_assessment(state)['status'] == 'needs_review'


def test_missing_evidence():
    state = {'policy_result': {'ok': True, 'policy_active_on_date': True}, 'retrieved_evidence': [], 'estimate': {'ok': True}}
    assert w.route_assessment(state)['status'] == 'needs_information'


def test_ready_for_human_review():
    state = {'policy_result': {'ok': True, 'policy_active_on_date': True}, 'retrieved_evidence': [{'chunk_id': 'x'}], 'estimate': {'ok': True}}
    assert w.route_assessment(state)['status'] == 'ready_for_human_review'


def test_claim_not_overwritten(monkeypatch):
    claim = {'ok': True, 'claim_id': 'CLM-1004', 'policy_number': 'POLICY-5004'}
    monkeypatch.setattr(w, 'get_claim_details', lambda claim_id: claim)
    assert w.load_claim({'claim_id': 'CLM-1004'})['claim'] == claim
