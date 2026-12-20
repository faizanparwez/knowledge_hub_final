import pytest
from pydantic import ValidationError

from knowledgehub.claims.tools import get_claim_details


def test_claim_found():
    result = get_claim_details("CLM-1004")

    assert result["ok"] is True
    assert result["claim_id"] == "CLM-1004"
    assert result["policy_number"] == "POLICY-5004"


def test_claim_not_found():
    result = get_claim_details("CLM-9999")

    assert result["ok"] is False
    assert result["error_code"] == "CLAIM_NOT_FOUND"


def test_invalid_claim_id():
    with pytest.raises(ValidationError):
        get_claim_details("INVALID")


from knowledgehub.claims.coverage import lookup_policy_coverage


def test_policy_coverage():
    result = lookup_policy_coverage(
        policy_number="POLICY-5004",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )

    assert result["ok"] is True
    assert result["policy_active_on_date"] is True
    assert result["coverage_result"] == "needs_review"
    assert "OD-ACC-001" in result["rule_ids"]


def test_policy_not_found():
    result = lookup_policy_coverage(
        policy_number="POLICY-9999",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )

    assert result["ok"] is False
    assert result["error_code"] == "POLICY_NOT_FOUND"


def test_invalid_incident_date():
    with pytest.raises(ValidationError):
        lookup_policy_coverage(
            policy_number="POLICY-5004",
            incident_date="2026-15-99",
            damage_type="front_bumper",
        )

from knowledgehub.claims.coverage import lookup_policy_coverage


def test_active_policy_coverage():
    result = lookup_policy_coverage(
        "POLICY-5004",
        "2026-10-18",
        "front_bumper",
    )

    assert result["ok"] is True
    assert result["policy_active_on_date"] is True
    assert result["coverage_result"] == "needs_review"
    assert "OD-ACC-001" in result["rule_ids"]


def test_expired_policy():
    result = lookup_policy_coverage(
        "POLICY-5004",
        "2027-02-01",
        "front_bumper",
    )

    assert result["coverage_result"] == "not_covered"
    assert "PERIOD-001" in result["rule_ids"]


def test_unknown_policy():
    result = lookup_policy_coverage(
        "POLICY-9999",
        "2026-10-18",
        "front_bumper",
    )

    assert result["ok"] is False
    assert result["error_code"] == "POLICY_NOT_FOUND"


def test_invalid_incident_date():
    with pytest.raises(ValidationError):
        lookup_policy_coverage(
            "POLICY-5004",
            "invalid-date",
            "front_bumper",
        )


def test_invalid_damage_type():
    with pytest.raises(ValidationError):
        lookup_policy_coverage(
            "POLICY-5004",
            "2026-10-18",
            "unknown_damage",
        )

from knowledgehub.claims.estimation import calculate_repair_estimate


def test_repair_estimate():
    result = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "moderate",
    )

    assert result["ok"] is True
    assert result["currency"] == "INR"
    assert result["parts_total"] == 20500
    assert result["labour_total"] == 4500
    assert result["tax"] == 4500
    assert result["total"] == 29500


def test_estimate_deterministic():
    first = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "moderate",
    )

    second = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "moderate",
    )

    assert first == second


def test_invalid_vehicle_type():
    with pytest.raises(ValidationError):
        calculate_repair_estimate(
            "front_bumper",
            "truck",
            "moderate",
        )


def test_invalid_severity():
    with pytest.raises(ValidationError):
        calculate_repair_estimate(
            "front_bumper",
            "hatchback",
            "extreme",
        )