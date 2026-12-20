import os
import secrets
from uuid import uuid4
from threading import RLock

from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from typing import Literal

from knowledgehub.generation.service import answer_question

from dotenv import load_dotenv

load_dotenv()
app = FastAPI(title="Northstar Assurance Knowledgehub",version="1.0.0")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)

# Development identities configured on the server.
# Never accept role or user_id from the request body.

USERS = {
    "officer_001": {
        "role": "claims_officer",
        "api_key": os.getenv("OFFICER_API_KEY"),
    },
    "reviewer_001": {
        "role": "claims_reviewer",
        "api_key": os.getenv("REVIEWER_API_KEY"),
    },
}

SESSIONS = {}
SESSION_LOCK = RLock()


def get_current_user(api_key: str | None = Depends(api_key_header)):
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="Missing API key",
        )

    for user_id, user in USERS.items():
        configured_key = user["api_key"]

        if (
            configured_key
            and secrets.compare_digest(api_key, configured_key)
        ):
            return {
                "user_id": user_id,
                "role": user["role"],
            }

    raise HTTPException(
        status_code=401,
        detail="Invalid API key",
    )


class QueryRequest(BaseModel):
    question: str = Field(min_length=1)

    source_types: list[
        Literal["policy", "sop", "historical_claim"]
    ] | None = None

    top_k: int | None = Field(
        default=None,
        ge=1,
        le=20,
    )

    department: str | None = None
    version: str | None = None
    effective_date: str | None = None


@app.post("/knowledge/session")
def create_session(
    user: dict = Depends(get_current_user),
):
    session_id = str(uuid4())

    with SESSION_LOCK:
        SESSIONS[session_id] = {
            "user_id": user["user_id"],
            "role": user["role"],
        }

    return {"session_id": session_id}


@app.post("/knowledge/query")
def query(
    request: QueryRequest,
    session_id: str,
    user: dict = Depends(get_current_user),
):
    with SESSION_LOCK:
        owner = SESSIONS.get(session_id)

    if (
        owner is None
        or owner["user_id"] != user["user_id"]
        or owner["role"] != user["role"]
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid or unauthorized session",
        )

    try:
        return answer_question(
            question=request.question,
            strategy="hybrid",
            source_types=request.source_types,
            top_k=request.top_k,
            session_id=session_id,
            user_id=user["user_id"],
            role=user["role"],
            department=request.department,
            version=request.version,
            effective_date=request.effective_date,
        )

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

# Day 36: authenticated, bounded preliminary assessment.
from knowledgehub.workflows.claim_assessment import run_assessment

@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, user: dict = Depends(get_current_user)):
    from knowledgehub.claims.schemas import ClaimDetailsRequest
    from pydantic import ValidationError
    try:
        ClaimDetailsRequest(claim_id=claim_id)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Invalid claim ID") from exc
    try:
        return run_assessment(claim_id, user_id=user["user_id"], role=user["role"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

# Append to src/knowledgehub/api/app.py
from knowledgehub.workflows.review import Decision, submit_for_review, decide, case_audit

@app.post('/claims/{claim_id}/submit-for-review')
def submit_claim_for_review(claim_id: str, user: dict = Depends(get_current_user)):
    if user['role'] != 'claims_officer':
        raise HTTPException(status_code=403, detail='Claims officer required')
    try:
        return submit_for_review(claim_id, user['user_id'])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@app.post('/reviews/{review_id}/decision')
def submit_review_decision(review_id: str, request: Decision, user: dict = Depends(get_current_user)):
    if user['role'] != 'claims_reviewer':
        raise HTTPException(status_code=403, detail='Claims reviewer required')
    try:
        return decide(review_id, user['user_id'], request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get('/cases/{case_id}/audit')
def get_case_audit(case_id: str, user: dict = Depends(get_current_user)):
    if user['role'] not in ('claims_officer', 'claims_reviewer'):
        raise HTTPException(status_code=403, detail='Unauthorized')
    return {'case_id': case_id, 'events': case_audit(case_id)}



# Append to src/knowledgehub/api/app.py after the Day 37 review routes.
from knowledgehub.workflows import review as review_store

@app.get('/reviews')
def list_reviews(status: Literal['pending_review', 'approved_for_progression', 'overridden', 'open_awaiting_information'] = 'pending_review',
                 user: dict = Depends(get_current_user)):
    if user['role'] != 'claims_reviewer':
        raise HTTPException(status_code=403, detail='Claims reviewer required')
    with review_store.LOCK:
        rows = review_store.CONN.execute(
            'SELECT review_id,claim_id,original_recommendation,status,created_at,evidence_json FROM reviews WHERE status=? ORDER BY created_at DESC LIMIT 100',
            (status,)).fetchall()
    import json
    return {'reviews': [{**{k: row[k] for k in ('review_id','claim_id','original_recommendation','status','created_at')},
                         'evidence': json.loads(row['evidence_json'])} for row in rows]}

from knowledgehub.claims.repository import get_claims

@app.get("/claims")
def browse_claims(user: dict = Depends(get_current_user)):
    return {"claims": get_claims()}
