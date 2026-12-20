"""Day 36: deterministic preliminary claims assessment, never a settlement decision."""
from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from threading import RLock
from typing import Any, TypedDict
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from knowledgehub.claims.tools import get_claim_details
from knowledgehub.claims.coverage import lookup_policy_coverage
from knowledgehub.claims.estimation import calculate_repair_estimate
from knowledgehub.retrieval.hybrid import hybrid_retrieve
from knowledgehub.security.filters import build_filters, metadata_matches
from knowledgehub.workflows.specialists import supervise_specialists


class AssessmentState(TypedDict, total=False):
    claim_id: str
    role: str
    user_id: str
    claim: dict[str, Any]
    policy_result: dict[str, Any]
    retrieved_evidence: list[dict[str, Any]]
    estimate: dict[str, Any]
    specialist_findings: dict[str, Any]
    preliminary_report: dict[str, Any]
    missing_information: list[str]
    errors: list[str]
    status: str
    trace: list[dict[str, Any]]


# The graph never mutates the claim returned by the authoritative repository.
def load_claim(state: AssessmentState) -> dict:
    result = get_claim_details(state['claim_id'])
    if not result.get('ok'):
        return {'errors': [result.get('error_code', 'CLAIM_LOOKUP_FAILED')], 'status': 'error'}
    return {'claim': result, 'status': 'processing'}


def _field(claim: dict, *names: str):
    for name in names:
        if claim.get(name) is not None:
            return claim[name]
    return None


def check_policy(state: AssessmentState) -> dict:
    claim = state['claim']
    values = (_field(claim, 'policy_number'), _field(claim, 'incident_date', 'date_of_incident'), _field(claim, 'damage_type'))
    missing = [name for name, value in zip(('policy_number', 'incident_date', 'damage_type'), values) if not value]
    if missing:
        return {'policy_result': {'ok': False, 'coverage_result': 'unknown'}, 'missing_information': missing}
    try:
        result = lookup_policy_coverage(policy_number=values[0], incident_date=str(values[1]), damage_type=values[2])
    except (ValueError, TypeError) as exc:
        return {'policy_result': {'ok': False, 'coverage_result': 'unknown'}, 'errors': [type(exc).__name__]}
    return {'policy_result': result}


def retrieve_evidence(state: AssessmentState) -> dict:
    # Build access filters from authenticated role, never from client-supplied document metadata.
    filters = build_filters(role=state['role'], source_types=['policy', 'sop'])
    claim = state['claim']
    query = f"{claim.get('damage_type', '')} {claim.get('policy_number', '')} coverage exclusions claim assessment"
    docs = hybrid_retrieve(query, top_k=8, filters=filters)
    evidence = []
    for doc in docs:
        metadata = dict(doc.metadata)
        if not metadata_matches(metadata, filters):
            continue
        cid = metadata.get('chunk_id')
        if cid:
            evidence.append({'chunk_id': str(cid), 'document_id': metadata.get('document_id'), 'source_type': metadata.get('source_type'), 'text': doc.page_content[:3000]})
    return {'retrieved_evidence': evidence}


def calculate_estimate(state: AssessmentState) -> dict:
    claim = state['claim']
    values = (_field(claim, 'damage_type'), _field(claim, 'vehicle_type'), _field(claim, 'severity', 'damage_severity'))
    missing = [name for name, value in zip(('damage_type', 'vehicle_type', 'severity'), values) if not value]
    if missing:
        return {'estimate': {'ok': False, 'error_code': 'INSUFFICIENT_ESTIMATE_INPUT'}, 'missing_information': list(dict.fromkeys(state.get('missing_information', []) + missing))}
    try:
        result = calculate_repair_estimate(damage_type=values[0], vehicle_type=values[1], severity=values[2])
    except (ValueError, TypeError) as exc:
        return {'estimate': {'ok': False, 'error_code': type(exc).__name__}}
    return {'estimate': result}


def route_assessment(state: AssessmentState) -> dict:
    policy = state.get('policy_result', {})
    missing = list(state.get('missing_information', []))
    if not state.get('retrieved_evidence'):
        missing.append('authoritative_policy_evidence')
    if not policy.get('ok'):
        missing.append('verified_policy_coverage')
    if not state.get('estimate', {}).get('ok'):
        missing.append('repair_estimate')
    missing = list(dict.fromkeys(missing))
    if policy.get('ok') and policy.get('policy_active_on_date') is False:
        status = 'needs_review'
    elif missing:
        status = 'needs_information'
    else:
        status = 'ready_for_human_review'
    return {'status': status, 'missing_information': missing}


SYSTEM_GAP_TOKENS = {
    'authoritative_policy_evidence',
    'authoritative_sop_evidence',
    'verified_policy_coverage',
    'repair_estimate',
}


def _build_estimate_comparison(claim: dict, policy: dict, estimate: dict) -> dict:
    claimed_amount = claim.get('estimated_damage_amount')
    rate_card_total = estimate.get('total') if estimate.get('ok') else None
    estimate_basis = estimate.get('estimate_basis') if estimate.get('ok') else None
    deductible = policy.get('deductible_inr')
    idv = policy.get('insured_declared_value')

    difference = None
    difference_pct = None
    variance_flag = None
    if (
        isinstance(claimed_amount, (int, float))
        and isinstance(rate_card_total, (int, float))
        and estimate_basis == 'rate_card_repair_estimate'
    ):
        difference = round(float(claimed_amount) - float(rate_card_total), 2)
        if rate_card_total > 0:
            difference_pct = round((difference / float(rate_card_total)) * 100, 1)
            if abs(difference_pct) >= 25:
                variance_flag = 'high_variance_review_sop_004'

    exceeds_idv = (
        isinstance(claimed_amount, (int, float))
        and isinstance(idv, (int, float))
        and idv > 0
        and float(claimed_amount) > float(idv)
    )
    return {
        'claimed_amount': claimed_amount,
        'rate_card_estimate': rate_card_total,
        'estimate_basis': estimate_basis,
        'difference_inr': difference,
        'difference_pct': difference_pct,
        'variance_flag': variance_flag,
        'deductible_inr': deductible,
        'insured_declared_value': idv,
        'exceeds_idv': exceeds_idv,
    }


def _recommendation_label(status: str, coverage: dict) -> str:
    coverage_result = coverage.get('coverage_result')
    if coverage.get('policy_active_on_date') is False:
        return 'Policy inactive on incident date — review required'
    if coverage_result == 'not_covered':
        return 'Likely not covered — human review required'
    if status == 'needs_information':
        return 'Additional information required'
    if status == 'needs_review':
        return 'Manual escalation review required'
    return 'Ready for human review'


def prepare_assessment(state: AssessmentState) -> dict:
    claim = state.get('claim') or {}
    policy = state.get('policy_result', {})
    evidence = state.get('retrieved_evidence', [])
    estimate = state.get('estimate', {})
    specialists = state.get('specialist_findings', {}) or {}
    all_missing = list(state.get('missing_information', []))
    system_gaps = [item for item in all_missing if item in SYSTEM_GAP_TOKENS]
    missing_documents = [item for item in all_missing if item not in SYSTEM_GAP_TOKENS]

    policy_spec = specialists.get('policy') if isinstance(specialists, dict) else {}
    evidence_spec = specialists.get('evidence') if isinstance(specialists, dict) else {}
    specialist_modes = {
        'policy': {
            'mode': policy_spec.get('mode', 'fallback') if isinstance(policy_spec, dict) else 'fallback',
            'fallback_reason': policy_spec.get('fallback_reason') if isinstance(policy_spec, dict) else None,
        },
        'evidence': {
            'mode': evidence_spec.get('mode', 'fallback') if isinstance(evidence_spec, dict) else 'fallback',
            'fallback_reason': evidence_spec.get('fallback_reason') if isinstance(evidence_spec, dict) else None,
        },
    }

    safe_claim = {
        k: claim.get(k)
        for k in (
            'claim_id', 'policy_number', 'incident_date', 'claim_status',
            'vehicle_type', 'damage_type', 'severity', 'reported_description',
            'estimated_damage_amount', 'assigned_team',
            'evidence_present', 'evidence_missing',
        )
        if k in claim
    }

    status = state['status']
    coverage_explanation = policy.get('explanation') or ''
    summary = (
        f"{_recommendation_label(status, policy)}. {coverage_explanation}".strip()
        if coverage_explanation
        else f"{_recommendation_label(status, policy)}. Preliminary assessment only; human review is mandatory."
    )

    report = {
        'claim_id': state['claim_id'],
        'claim_summary': safe_claim,
        'summary': summary,
        'policy_status': policy.get('policy_active_on_date'),
        'coverage_result': policy.get('coverage_result', 'unknown'),
        'policy_result': policy,
        'citations': [e['chunk_id'] for e in evidence],
        'evidence_excerpts': [
            {
                'chunk_id': e['chunk_id'],
                'document_id': e.get('document_id'),
                'source_type': e.get('source_type'),
                'text': str(e.get('text', ''))[:700],
            }
            for e in evidence
        ],
        'missing_information': all_missing,
        'missing_documents': missing_documents,
        'system_gaps': system_gaps,
        'estimate': estimate,
        'estimate_comparison': _build_estimate_comparison(claim, policy, estimate),
        'specialist_findings': specialists,
        'specialist_modes': specialist_modes,
        'uncertainty': 'Retrieved evidence and indicative estimates do not constitute approval or settlement.',
        'recommendation': status,
        'recommendation_label': _recommendation_label(status, policy),
        'status': status,
    }
    return {'preliminary_report': report}


def _after_claim(state: AssessmentState) -> str:
    return 'stop' if state.get('status') == 'error' else 'continue'


def _trace_node(name, fn):
    def wrapped(state):
        started = time.perf_counter()
        try:
            update = fn(state)
            outcome = 'ok'
        except Exception:
            # No exception text, claim contents, or secrets in trace.
            update = {'status': 'error', 'errors': [f'{name.upper()}_FAILED']}
            outcome = 'error'
        trace = list(state.get('trace', []))
        trace.append({'node': name, 'duration_ms': round((time.perf_counter() - started) * 1000, 2), 'status': outcome,
                      'summary': {'result_status': update.get('status', 'completed'), 'evidence_count': len(update.get('retrieved_evidence', []))}})
        return {**update, 'trace': trace}
    return wrapped


def build_graph(checkpointer):
    graph = StateGraph(AssessmentState)
    for name, fn in [('load_claim', load_claim), ('check_policy', check_policy), ('retrieve_evidence', retrieve_evidence),
                     ('calculate_estimate', calculate_estimate), ('route_assessment', route_assessment), ('supervise_specialists', supervise_specialists), ('prepare_assessment', prepare_assessment)]:
        graph.add_node(name, _trace_node(name, fn))
    graph.add_edge(START, 'load_claim')
    graph.add_conditional_edges('load_claim', _after_claim, {'stop': END, 'continue': 'check_policy'})
    graph.add_edge('check_policy', 'retrieve_evidence')
    graph.add_edge('retrieve_evidence', 'calculate_estimate')
    graph.add_edge('calculate_estimate', 'route_assessment')
    graph.add_edge('route_assessment', 'supervise_specialists')
    graph.add_edge('supervise_specialists', 'prepare_assessment')
    graph.add_edge('prepare_assessment', END)
    return graph.compile(checkpointer=checkpointer)


_LOCK = RLock()
_CONN = None
_GRAPH = None
_RECENT_ASSESSMENTS: dict[tuple[str, str], dict] = {}
_MAX_RECENT_ASSESSMENTS = 50


def get_cached_assessment(*, user_id: str, claim_id: str, execution_id: str) -> dict | None:
    """Return a recent server-generated assessment belonging to this officer and claim."""
    with _LOCK:
        entry = _RECENT_ASSESSMENTS.get((user_id, execution_id))
        if entry and entry.get('claim_id') == claim_id:
            return entry
    return None


def get_graph():
    global _CONN, _GRAPH
    with _LOCK:
        if _GRAPH is None:
            project_root = Path(__file__).resolve().parents[3]

            db = Path(
                os.getenv(
                    "KNOWLEDGEHUB_CHECKPOINT_DB",
                    str(project_root / "data" / "checkpoints" / "day36.sqlite"),
                )
            ).resolve()
            db.parent.mkdir(parents=True, exist_ok=True)
            _CONN = sqlite3.connect(str(db), check_same_thread=False)
            _GRAPH = build_graph(SqliteSaver(_CONN))
        return _GRAPH


def run_assessment(claim_id: str, *, user_id: str, role: str, thread_id: str | None = None) -> dict:
    if role not in ('claims_officer', 'claims_reviewer'):
        raise PermissionError('Unauthorized role')
    # Never let caller reuse another user's checkpoint thread. Fresh execution each request.
    execution_id = str(uuid4())
    state = {'claim_id': claim_id, 'user_id': user_id, 'role': role, 'missing_information': [], 'errors': [], 'trace': []}
    with _LOCK:  # SQLite saver connection is shared; serialize checkpoint operations.
        result = get_graph().invoke(state, config={'configurable': {'thread_id': f'{user_id}:{execution_id}'}, 'recursion_limit': 12})
    if result.get('status') == 'error':
        return {'claim_id': claim_id, 'status': 'error', 'errors': result.get('errors', []), 'trace': result.get('trace', []), 'execution_id': execution_id}
    output = {**result['preliminary_report'], 'trace': result.get('trace', []), 'execution_id': execution_id}
    with _LOCK:
        if len(_RECENT_ASSESSMENTS) >= _MAX_RECENT_ASSESSMENTS:
            oldest_key = next(iter(_RECENT_ASSESSMENTS))
            _RECENT_ASSESSMENTS.pop(oldest_key, None)
        _RECENT_ASSESSMENTS[(user_id, execution_id)] = output
    return output
