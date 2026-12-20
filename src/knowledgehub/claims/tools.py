from knowledgehub.claims.repository import get_claims
from knowledgehub.claims.schemas import ClaimDetailsRequest

def get_claim_details(claim_id: str) -> dict:
    request = ClaimDetailsRequest(claim_id=claim_id)
    for claim in get_claims():
        if claim["claim_id"] == request.claim_id:
            return {"ok": True, **claim}
    return {"ok": False, "error_code": "CLAIM_NOT_FOUND"}
