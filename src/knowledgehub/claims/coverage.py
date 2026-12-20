from datetime import date

from knowledgehub.claims.repository import (
    get_policies,
    get_coverage_rules,
)
from knowledgehub.claims.schemas import PolicyCoverageRequest

BODY_DAMAGE = {
    "front_bumper",
    "rear_bumper",
    "windscreen",
    "rear_door",
    "side_mirror",
    "front_fender",
}


def lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str,
) -> dict:

    request = PolicyCoverageRequest(
        policy_number=policy_number,
        incident_date=incident_date,
        damage_type=damage_type,
    )

    policies = get_policies()

    policy = next(
        (
            p for p in policies
            if p["policy_number"] == request.policy_number
        ),
        None,
    )

    if policy is None:
        return {
            "ok": False,
            "error_code": "POLICY_NOT_FOUND",
        }

    rules = {
        rule["rule_id"]: rule
        for rule in get_coverage_rules()["rules"]
    }

    incident = request.incident_date

    effective = date.fromisoformat(policy["effective_date"])
    expiry = date.fromisoformat(policy["expiry_date"])

    cancellation = policy.get("cancelled_effective_date")

    cancelled = (
        cancellation is not None
        and incident >= date.fromisoformat(cancellation)
    )

    within_period = effective <= incident <= expiry

    policy_active = within_period and not cancelled

    policy_context = {
        "policy_type": policy.get("policy_type"),
        "policy_record_status": policy.get("status"),
        "effective_date": policy.get("effective_date"),
        "expiry_date": policy.get("expiry_date"),
        "cancelled_effective_date": cancellation,
        "insured_declared_value": policy.get("insured_declared_value"),
        "deductible_inr": policy.get("deductible_inr"),
    }

    def result(coverage, rule_id, exclusions_checked):
        rule = rules[rule_id]

        return {
            "ok": True,
            "policy_number": request.policy_number,
            "incident_date": incident.isoformat(),
            "damage_type": request.damage_type,
            "policy_active_on_date": policy_active,
            "coverage_result": coverage,
            "applicable_clause_ids": [policy["document_id"]],
            "exclusions_checked": exclusions_checked,
            "rule_ids": [rule_id],
            "explanation": rule["reason"],
            "assessment": "preliminary",
            **policy_context,
        }

    if not within_period:
        return result(
            "not_covered",
            "PERIOD-001",
            ["policy_period"],
        )

    if cancelled:
        return result(
            "not_covered",
            "CANCEL-001",
            ["policy_cancellation"],
        )

    if request.damage_type == "engine_failure":
        return result(
            "not_covered",
            "WEAR-001",
            ["mechanical_breakdown"],
        )

    if policy["policy_type"] == "third_party_only":
        return result(
            "not_covered",
            "TP-OWN-001",
            ["own_vehicle_damage"],
        )

    if policy["policy_type"] == "comprehensive":

        if request.damage_type in BODY_DAMAGE:
            return result(
                "needs_review",
                "OD-ACC-001",
                ["accidental_damage", "policy_exclusions"],
            )

        if request.damage_type == "theft":
            return result(
                "needs_review",
                "THEFT-001",
                ["theft_evidence"],
            )

        if request.damage_type == "fire_damage":
            return result(
                "needs_review",
                "FIRE-001",
                ["fire_evidence"],
            )

    return {
        "ok": True,
        "policy_number": request.policy_number,
        "incident_date": incident.isoformat(),
        "damage_type": request.damage_type,
        "policy_active_on_date": policy_active,
        "coverage_result": "needs_review",
        "applicable_clause_ids": [],
        "exclusions_checked": [],
        "rule_ids": [],
        "explanation": "No matching deterministic coverage rule.",
        "assessment": "preliminary",
        **policy_context,
    }