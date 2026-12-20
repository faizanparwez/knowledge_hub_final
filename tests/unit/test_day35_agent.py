from unittest.mock import MagicMock, patch

from pydantic import ValidationError

from knowledgehub.agents.claims_assistant import (
    execute_tool,
    extract_text,
    run_claims_assistant,
)


def test_extract_text():
    content = [
        {"type": "text", "text": "Hello"},
        {"type": "text", "text": "World"},
    ]

    assert extract_text(content) == "Hello\nWorld"


def test_valid_tool_execution():
    result, execution = execute_tool(
        "get_claim_details",
        {"claim_id": "CLM-1004"},
    )

    assert result["ok"] is True
    assert execution["status"] == "success"
    assert execution["error_code"] is None
    assert execution["duration_ms"] >= 0


def test_unknown_claim_execution():
    result, execution = execute_tool(
        "get_claim_details",
        {"claim_id": "CLM-9999"},
    )

    assert result["ok"] is False
    assert execution["error_code"] == "CLAIM_NOT_FOUND"


def test_invalid_arguments():
    result, execution = execute_tool(
        "get_claim_details",
        {"claim_id": "INVALID"},
    )

    assert result["ok"] is False
    assert execution["error_code"] == "INVALID_ARGUMENTS"


def test_unknown_tool():
    result, execution = execute_tool(
        "nonexistent_tool",
        {},
    )

    assert result["ok"] is False
    assert execution["error_code"] == "UNKNOWN_TOOL"


def test_invalid_date():
    result, execution = execute_tool(
        "lookup_policy_coverage",
        {
            "policy_number": "POLICY-5004",
            "incident_date": "invalid-date",
            "damage_type": "front_bumper",
        },
    )

    assert result["ok"] is False
    assert execution["error_code"] == "INVALID_ARGUMENTS"


def test_invalid_vehicle():
    result, execution = execute_tool(
        "calculate_repair_estimate",
        {
            "damage_type": "front_bumper",
            "vehicle_type": "truck",
            "severity": "moderate",
        },
    )

    assert result["ok"] is False
    assert execution["error_code"] == "INVALID_ARGUMENTS"


def test_deterministic_estimate():
    arguments = {
        "damage_type": "front_bumper",
        "vehicle_type": "hatchback",
        "severity": "moderate",
    }

    first, _ = execute_tool(
        "calculate_repair_estimate",
        arguments,
    )

    second, _ = execute_tool(
        "calculate_repair_estimate",
        arguments,
    )

    assert first == second
    assert first["total"] == 29500


def test_empty_question():
    with patch(
        "knowledgehub.agents.claims_assistant.llm"
    ) as mock_llm:

        try:
            run_claims_assistant("")
            assert False, "Expected ValueError"
        except ValueError:
            pass

        mock_llm.assert_not_called()


def test_downstream_tool_blocked_before_claim_lookup():

    fake_response = MagicMock()
    fake_response.tool_calls = [
        {
            "id": "call_1",
            "name": "lookup_policy_coverage",
            "args": {
                "policy_number": "POLICY-5004",
                "incident_date": "2026-10-18",
                "damage_type": "front_bumper",
            },
        }
    ]

    final_response = MagicMock()
    final_response.tool_calls = []
    final_response.content = "Claim lookup required."

    fake_model = MagicMock()
    fake_model.invoke.side_effect = [
        fake_response,
        final_response,
    ]

    with patch(
        "knowledgehub.agents.claims_assistant.llm"
    ) as mock_llm:

        mock_llm.return_value.bind_tools.return_value = fake_model

        result = run_claims_assistant(
            "Review policy coverage"
        )

    assert result["tool_history"][0]["error_code"] == (
        "CLAIM_LOOKUP_REQUIRED"
    )