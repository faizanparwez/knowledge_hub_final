"""FastAPI backend for Northstar Assurance KnowledgeHub."""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from threading import RLock
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)

from knowledgehub.claims.repository import get_claims, get_policies  # noqa: E402
from knowledgehub.claims.schemas import ClaimDetailsRequest  # noqa: E402
from knowledgehub.claims.tools import get_claim_details  # noqa: E402
from knowledgehub.generation.service import answer_question  # noqa: E402
from knowledgehub.ingestion.indexer import get_collection_status  # noqa: E402
from knowledgehub.workflows.claim_assessment import run_assessment  # noqa: E402
from knowledgehub.workflows.review import (  # noqa: E402
    Decision,
    case_audit,
    decide,
    list_reviews as fetch_reviews,
    submit_for_review,
)

app = FastAPI(title="Northstar Assurance KnowledgeHub", version="1.1.0")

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

SESSIONS: dict[str, dict[str, str]] = {}
SESSION_LOCK = RLock()


def _validate_claim_id(claim_id: str) -> str:
    try:
        validated = ClaimDetailsRequest(claim_id=claim_id)
        return validated.claim_id
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Invalid claim ID") from exc


def get_current_user(api_key: str | None = Depends(api_key_header)):
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="Missing API key",
        )

    for user_id, user in USERS.items():
        configured_key = user["api_key"]
        if configured_key and secrets.compare_digest(api_key, configured_key):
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
    source_types: list[Literal["policy", "sop", "historical_claim"]] | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)
    department: str | None = None
    version: str | None = None
    effective_date: str | None = None


class SubmitReviewRequest(BaseModel):
    execution_id: str | None = None


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": app.version,
        "llm_configured": bool(os.getenv("GOOGLE_API_KEY")),
        "auth_keys_configured": {
            "officer": bool(USERS["officer_001"]["api_key"]),
            "reviewer": bool(USERS["reviewer_001"]["api_key"]),
        },
        "claims_count": len(get_claims()),
        "policies_count": len(get_policies()),
        "chat_model": os.getenv("KNOWLEDGEHUB_CHAT_MODEL", "gemini-3.5-flash-lite"),
        "specialist_model": os.getenv("KNOWLEDGEHUB_SPECIALIST_MODEL", "gemini-3.5-flash-lite"),
        "vector_store": get_collection_status(),
    }


@app.get("/me")
def whoami(user: dict = Depends(get_current_user)):
    return user


@app.post("/knowledge/session")
def create_session(user: dict = Depends(get_current_user)):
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
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/claims")
def browse_claims(user: dict = Depends(get_current_user)):
    policies = {p["policy_number"]: p for p in get_policies()}
    enriched = []
    for claim in get_claims():
        policy = policies.get(claim.get("policy_number"), {})
        enriched.append({
            **claim,
            "policy_type": policy.get("policy_type"),
            "policy_status": policy.get("status"),
            "insured_declared_value": policy.get("insured_declared_value"),
            "deductible_inr": policy.get("deductible_inr"),
        })
    return {"claims": enriched}


@app.get("/claims/{claim_id}")
def get_single_claim(claim_id: str, user: dict = Depends(get_current_user)):
    valid_id = _validate_claim_id(claim_id)
    claim = get_claim_details(valid_id)
    if not claim.get("ok"):
        raise HTTPException(status_code=404, detail="Claim not found")
    policies = {p["policy_number"]: p for p in get_policies()}
    return {
        "claim": claim,
        "policy": policies.get(claim.get("policy_number")),
    }


@app.get("/policies")
def browse_policies(user: dict = Depends(get_current_user)):
    return {"policies": get_policies()}


@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, user: dict = Depends(get_current_user)):
    valid_id = _validate_claim_id(claim_id)
    try:
        return run_assessment(valid_id, user_id=user["user_id"], role=user["role"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/claims/{claim_id}/submit-for-review")
def submit_claim_for_review(
    claim_id: str,
    body: SubmitReviewRequest | None = None,
    user: dict = Depends(get_current_user),
):
    if user["role"] != "claims_officer":
        raise HTTPException(status_code=403, detail="Claims officer required")
    valid_id = _validate_claim_id(claim_id)
    try:
        return submit_for_review(
            valid_id,
            user["user_id"],
            execution_id=body.execution_id if body else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/reviews/{review_id}/decision")
def submit_review_decision(
    review_id: str,
    request: Decision,
    user: dict = Depends(get_current_user),
):
    if user["role"] != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Claims reviewer required")
    try:
        return decide(review_id, user["user_id"], request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/reviews")
def list_reviews(
    status: Literal[
        "pending_review",
        "approved_for_progression",
        "overridden",
        "open_awaiting_information",
        "all",
    ] = "pending_review",
    user: dict = Depends(get_current_user),
):
    if user["role"] != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Claims reviewer required")
    return {"reviews": fetch_reviews(status=status, limit=100)}


@app.get("/cases/{case_id}/audit")
def get_case_audit(case_id: str, user: dict = Depends(get_current_user)):
    if user["role"] not in ("claims_officer", "claims_reviewer"):
        raise HTTPException(status_code=403, detail="Unauthorized")
    valid_id = _validate_claim_id(case_id)
    return {"case_id": valid_id, "events": case_audit(valid_id)}
