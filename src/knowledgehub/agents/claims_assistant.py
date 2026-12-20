from langchain_core.tools import StructuredTool

from knowledgehub.claims.schemas import (
    ClaimDetailsRequest,
    PolicyCoverageRequest,
    RepairEstimateRequest,
)

from knowledgehub.claims.tools import get_claim_details
from knowledgehub.claims.coverage import lookup_policy_coverage
from knowledgehub.claims.estimation import calculate_repair_estimate


claim_details_tool = StructuredTool.from_function(
    func=get_claim_details,
    name="get_claim_details",
    description=(
        "Retrieve authoritative stored details for a claim ID. "
        "MUST be called whenever the user asks about a specific claim. "
        "Never invent claim information."
    ),
    args_schema=ClaimDetailsRequest,
)


coverage_tool = StructuredTool.from_function(
    func=lookup_policy_coverage,
    name="lookup_policy_coverage",
    description=(
        "Determine preliminary policy coverage using deterministic "
        "Python rules. MUST be called whenever the user asks whether "
        "a policy covers damage. Never determine coverage yourself."
    ),
    args_schema=PolicyCoverageRequest,
)


estimate_tool = StructuredTool.from_function(
    func=calculate_repair_estimate,
    name="calculate_repair_estimate",
    description=(
        "Calculate an indicative repair estimate using the synthetic "
        "rate card. MUST be called whenever the user requests a "
        "repair estimate. Never calculate costs yourself."
    ),
    args_schema=RepairEstimateRequest,
)


TOOLS = [
    claim_details_tool,
    coverage_tool,
    estimate_tool,
]

TOOL_MAP = {
    tool.name: tool
    for tool in TOOLS
}


import json
import logging
import time

from pydantic import ValidationError

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from knowledgehub.generation.model import llm


logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are KnowledgeHub, a motor insurance claims assistant.

Rules:
1. Use tools to retrieve authoritative claim and policy information.
2. Never invent claim details, coverage decisions or repair costs.
3. For claim-specific questions, call get_claim_details first.
4. Use lookup_policy_coverage for coverage questions.
5. Use calculate_repair_estimate for repair estimate questions.
6. Use values returned by tools rather than guessing missing arguments.
7. If a claim is not found, clearly explain that it was not found.
8. Coverage assessments are preliminary, not final approvals.
9. Repair estimates are indicative, not settlement authorisations.
10. Clearly distinguish stored claim estimates from calculated estimates.
11. Do not call downstream tools when required claim data is unavailable.
"""


import json
import logging
import time

from pydantic import ValidationError

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from knowledgehub.generation.model import llm


logger = logging.getLogger(__name__)


def extract_text(content):
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
        )

    return str(content)


def execute_tool(tool_name: str, arguments: dict):

    start = time.perf_counter()

    error_code = None
    validated_arguments = None

    try:
        if tool_name not in TOOL_MAP:
            error_code = "UNKNOWN_TOOL"

            result = {
                "ok": False,
                "error_code": error_code,
            }

        else:
            tool = TOOL_MAP[tool_name]

            validated = tool.args_schema.model_validate(
                arguments
            )

            validated_arguments = validated.model_dump(
                mode="json"
            )

            result = tool.invoke(validated_arguments)

            if not isinstance(result, dict):
                raise TypeError("Tool returned an invalid response")

            error_code = result.get("error_code")

    except (ValidationError, ValueError, TypeError):
        error_code = "INVALID_ARGUMENTS"

        result = {
            "ok": False,
            "error_code": error_code,
        }

    except Exception:
        error_code = "TOOL_EXECUTION_ERROR"

        result = {
            "ok": False,
            "error_code": error_code,
        }

        logger.exception(
            "Tool execution failed: %s",
            tool_name,
        )

    duration_ms = round(
        (time.perf_counter() - start) * 1000,
        2,
    )

    execution = {
        "tool_name": tool_name,
        "arguments": validated_arguments,
        "status": (
            "success"
            if result.get("ok") is True
            else "error"
        ),
        "duration_ms": duration_ms,
        "error_code": error_code,
    }

    logger.info(
        "tool=%s status=%s duration_ms=%s error_code=%s arguments=%s",
        tool_name,
        execution["status"],
        duration_ms,
        error_code,
        validated_arguments,
    )

    return result, execution


def run_claims_assistant(
    question: str,
    max_iterations: int = 8,
):

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be a non-empty string")

    if max_iterations < 1:
        raise ValueError("max_iterations must be positive")

    model = llm().bind_tools(TOOLS)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=question),
    ]

    tool_history = []

    claim_verified = False
    claim_details = None
    blocked = False

    for _ in range(max_iterations):

        response = model.invoke(messages)

        messages.append(response)

        if not response.tool_calls:
            return {
                "answer": extract_text(response.content),
                "tool_history": tool_history,
            }

        for call in response.tool_calls:

            tool_name = call["name"]
            arguments = call["args"]

            # Downstream tools require a verified claim.
            if tool_name in {
                "lookup_policy_coverage",
                "calculate_repair_estimate",
            } and not claim_verified:

                result = {
                    "ok": False,
                    "error_code": "CLAIM_LOOKUP_REQUIRED",
                }

                execution = {
                    "tool_name": tool_name,
                    "arguments": None,
                    "status": "error",
                    "duration_ms": 0,
                    "error_code": "CLAIM_LOOKUP_REQUIRED",
                }

            elif blocked:
                result = {
                    "ok": False,
                    "error_code": "CLAIM_NOT_FOUND",
                }

                execution = {
                    "tool_name": tool_name,
                    "arguments": None,
                    "status": "error",
                    "duration_ms": 0,
                    "error_code": "CLAIM_NOT_FOUND",
                }

            else:
                # Prevent Gemini from changing verified claim facts.
                if claim_verified and tool_name == "lookup_policy_coverage":
                    arguments = {
                        "policy_number": claim_details["policy_number"],
                        "incident_date": claim_details["incident_date"],
                        "damage_type": claim_details["damage_type"],
                    }

                elif claim_verified and tool_name == "calculate_repair_estimate":
                    arguments = {
                        "damage_type": claim_details["damage_type"],
                        "vehicle_type": claim_details["vehicle_type"],
                        "severity": claim_details["severity"],
                    }

                result, execution = execute_tool(
                    tool_name,
                    arguments,
                )

                if tool_name == "get_claim_details":
                    if result.get("ok") is True:
                        claim_verified = True
                        claim_details = result

                    elif result.get("error_code") == "CLAIM_NOT_FOUND":
                        blocked = True

            tool_history.append(execution)

            messages.append(
                ToolMessage(
                    content=json.dumps(result),
                    tool_call_id=call["id"],
                )
            )

    return {
        "answer": (
            "Unable to complete the assessment within "
            "the permitted tool execution steps."
        ),
        "tool_history": tool_history,
    }