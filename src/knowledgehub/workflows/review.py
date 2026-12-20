"""Day 37 persistent human review with LangGraph interrupt/resume."""
from __future__ import annotations
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Literal, TypedDict
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel, Field, model_validator
from knowledgehub.workflows.claim_assessment import (
    get_cached_assessment,
    run_assessment,
)

LOCK = RLock()
ROOT = Path(__file__).resolve().parents[3]
DB = Path(os.getenv('KNOWLEDGEHUB_REVIEW_DB', str(ROOT / 'data' / 'checkpoints' / 'day37_reviews.sqlite')))
DB.parent.mkdir(parents=True, exist_ok=True)
CONN = sqlite3.connect(str(DB), check_same_thread=False)
CONN.row_factory = sqlite3.Row


def init_db():
    with LOCK, CONN:
        CONN.executescript('''
        CREATE TABLE IF NOT EXISTS reviews (
            review_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL,
            officer_id TEXT NOT NULL, thread_id TEXT NOT NULL UNIQUE,
            original_recommendation TEXT NOT NULL, rationale TEXT NOT NULL,
            evidence_json TEXT NOT NULL, status TEXT NOT NULL,
            human_decision TEXT, final_recommendation TEXT,
            reviewer_id TEXT, reason TEXT, missing_json TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, review_id TEXT NOT NULL,
            claim_id TEXT NOT NULL, actor_id TEXT NOT NULL,
            old_status TEXT, new_status TEXT NOT NULL, decision TEXT NOT NULL,
            reason TEXT, timestamp TEXT NOT NULL
        );''')


def now():
    return datetime.now(timezone.utc).isoformat()


class Decision(BaseModel):
    decision: Literal['approve', 'override', 'request_more_information']
    new_recommendation: str | None = None
    reason: str | None = None
    missing_items: list[str] = Field(default_factory=list)

    @model_validator(mode='after')
    def validate_decision(self):
        if self.decision == 'override':
            if not self.reason or not self.reason.strip():
                raise ValueError('Override requires reason and new_recommendation')
            if not self.new_recommendation or not self.new_recommendation.strip():
                raise ValueError('Override requires reason and new_recommendation')
            self.reason = self.reason.strip()
            self.new_recommendation = self.new_recommendation.strip()
        if self.decision == 'request_more_information':
            cleaned = [item.strip() for item in self.missing_items if isinstance(item, str) and item.strip()]
            if not cleaned:
                raise ValueError('Missing items required for request_more_information')
            self.missing_items = cleaned
        return self


class ReviewState(TypedDict, total=False):
    review_id: str
    claim_id: str
    original_recommendation: str
    evidence: list
    decision: dict


def await_reviewer(state: ReviewState):
    decision = interrupt({'review_id': state['review_id'], 'claim_id': state['claim_id'],
                          'recommendation': state['original_recommendation'], 'evidence': state['evidence']})
    return {'decision': decision}


def make_graph():
    builder = StateGraph(ReviewState)
    builder.add_node('await_reviewer', await_reviewer)
    builder.add_edge(START, 'await_reviewer')
    builder.add_edge('await_reviewer', END)
    return builder.compile(checkpointer=SqliteSaver(CONN))

init_db()
GRAPH = make_graph()


def _audit(review_id, claim_id, actor, old, new, decision, reason):
    CONN.execute('INSERT INTO audit (review_id,claim_id,actor_id,old_status,new_status,decision,reason,timestamp) VALUES (?,?,?,?,?,?,?,?)',
                 (review_id, claim_id, actor, old, new, decision, reason, now()))


def submit_for_review(
    claim_id: str,
    officer_id: str,
    *,
    execution_id: str | None = None,
) -> dict:
    # NOTE: Blocks both pending reviews and cases awaiting information until a
    # future explicit evidence-received/reopen transition is implemented.
    with LOCK:
        existing = CONN.execute(
            "SELECT review_id,status FROM reviews WHERE claim_id=? AND status IN ('pending_review','open_awaiting_information') LIMIT 1",
            (claim_id,),
        ).fetchone()
        if existing:
            raise ValueError(f"Active review {existing['review_id']} already exists ({existing['status']})")

    # Reuse the officer's just-completed server-side assessment when available
    # so we don't pay double LLM latency or risk diverging recommendations.
    report = (
        get_cached_assessment(
            user_id=officer_id,
            claim_id=claim_id,
            execution_id=execution_id,
        )
        if execution_id
        else None
    )
    if report is None:
        report = run_assessment(claim_id, user_id=officer_id, role='claims_officer')
    if report.get('status') == 'error':
        raise ValueError(f"Assessment failed: {report.get('errors')}")
    review_id, thread_id = str(uuid4()), str(uuid4())
    recommendation = report.get('status', 'needs_review')
    evidence = (
        report.get("retrieved_evidence")
        or report.get("evidence_references")
        or report.get("citations")
        or []
    )
    rationale = json.dumps(report, default=str)
    with LOCK:
        with CONN:
            CONN.execute(
                'INSERT INTO reviews (review_id,claim_id,officer_id,thread_id,original_recommendation,rationale,evidence_json,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
                (review_id, claim_id, officer_id, thread_id, recommendation, rationale, json.dumps(evidence), 'pending_review', now(), now()),
            )
            _audit(review_id, claim_id, officer_id, None, 'pending_review', 'submit', None)
        GRAPH.invoke(
            {'review_id': review_id, 'claim_id': claim_id, 'original_recommendation': recommendation, 'evidence': evidence},
            config={'configurable': {'thread_id': thread_id}},
        )
    return {
        'review_id': review_id,
        'claim_id': claim_id,
        'status': 'pending_review',
        'original_recommendation': recommendation,
        'report': report,
    }


def decide(review_id: str, reviewer_id: str, decision: Decision) -> dict:
    with LOCK:
        row = CONN.execute('SELECT * FROM reviews WHERE review_id=?', (review_id,)).fetchone()
        if row is None:
            raise KeyError('Review not found')
        if row['status'] != 'pending_review':
            raise ValueError('Review already decided')
        if row['officer_id'] == reviewer_id:
            raise PermissionError('Submitter cannot review their own case')
        snapshot = GRAPH.get_state({'configurable': {'thread_id': row['thread_id']}})
        if not snapshot.next:
            raise ValueError('Review checkpoint is not paused')
        result = GRAPH.invoke(Command(resume=decision.model_dump()), config={'configurable': {'thread_id': row['thread_id']}})
        if result.get('decision', {}).get('decision') != decision.decision:
            raise RuntimeError('Checkpoint resume mismatch')
        new_status = {'approve': 'approved_for_progression', 'override': 'overridden', 'request_more_information': 'open_awaiting_information'}[decision.decision]
        final = decision.new_recommendation if decision.decision == 'override' else row['original_recommendation']
        with CONN:
            CONN.execute('UPDATE reviews SET status=?,human_decision=?,final_recommendation=?,reviewer_id=?,reason=?,missing_json=?,updated_at=? WHERE review_id=?',
                         (new_status, decision.decision, final, reviewer_id, decision.reason, json.dumps(decision.missing_items), now(), review_id))
            _audit(review_id, row['claim_id'], reviewer_id, row['status'], new_status, decision.decision, decision.reason)
        return {'review_id': review_id, 'claim_id': row['claim_id'], 'status': new_status,
                'original_recommendation': row['original_recommendation'], 'final_recommendation': final,
                'decision': decision.decision, 'missing_items': decision.missing_items}


def list_reviews(status: str | None = 'pending_review', limit: int = 100) -> list[dict]:
    query = (
        'SELECT review_id,claim_id,officer_id,original_recommendation,rationale,'
        'evidence_json,status,human_decision,final_recommendation,reviewer_id,'
        'reason,missing_json,created_at,updated_at FROM reviews'
    )
    params: tuple = ()
    if status and status != 'all':
        query += ' WHERE status=?'
        params = (status, limit)
    else:
        params = (limit,)
    query += ' ORDER BY created_at DESC LIMIT ?'
    with LOCK:
        rows = CONN.execute(query, params).fetchall()
    items = []
    for row in rows:
        try:
            preliminary_report = json.loads(row['rationale']) if row['rationale'] else None
        except (TypeError, ValueError):
            preliminary_report = None
        try:
            evidence = json.loads(row['evidence_json']) if row['evidence_json'] else []
        except (TypeError, ValueError):
            evidence = []
        try:
            missing_items = json.loads(row['missing_json']) if row['missing_json'] else []
        except (TypeError, ValueError):
            missing_items = []
        items.append({
            'review_id': row['review_id'],
            'claim_id': row['claim_id'],
            'officer_id': row['officer_id'],
            'original_recommendation': row['original_recommendation'],
            'status': row['status'],
            'human_decision': row['human_decision'],
            'final_recommendation': row['final_recommendation'],
            'reviewer_id': row['reviewer_id'],
            'reason': row['reason'],
            'missing_items': missing_items,
            'created_at': row['created_at'],
            'updated_at': row['updated_at'],
            'evidence': evidence,
            'preliminary_report': preliminary_report,
        })
    return items


def case_audit(claim_id: str) -> list[dict]:
    with LOCK:
        rows = CONN.execute('SELECT review_id,claim_id,actor_id,old_status,new_status,decision,reason,timestamp FROM audit WHERE claim_id=? ORDER BY id', (claim_id,)).fetchall()
        return [dict(r) for r in rows]
