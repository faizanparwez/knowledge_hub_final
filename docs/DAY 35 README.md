# Day 35: Gemini Function Calling and Claims Tools

## Overview

Day 35 extends **KnowledgeHub**, the Northstar Assurance synthetic motor-insurance knowledge and claims-assistance project, with Gemini function calling. Instead of inventing claim facts, deciding coverage in natural language, or estimating repair costs itself, the assistant invokes deterministic Python tools and explains their returned results.


## Business objective

Provide an auditable, preliminary claim review using stored synthetic claim records, policy coverage rules, and a repair rate card. The output is **not** a final coverage approval, settlement decision, or repair authorization.

## Implemented tools

| Tool | Input | Behavior |
| --- | --- | --- |
| `get_claim_details` | `claim_id` | Retrieves stored claim facts; returns `CLAIM_NOT_FOUND` for unknown IDs. |
| `lookup_policy_coverage` | `policy_number`, `incident_date`, `damage_type` | Applies Python policy-period, cancellation, exclusion, and damage-specific rules; returns `covered`, `not_covered`, or `needs_review` as applicable. |
| `calculate_repair_estimate` | `damage_type`, `vehicle_type`, `severity` | Uses the synthetic rate card to compute parts, labour, severity adjustment, tax, and indicative total. |

Pydantic request schemas reject unsupported identifiers, dates, vehicle types, damage types, and severity values. Identical valid estimate inputs produce identical outputs.

## Architecture and execution flow

1. A user asks Gemini to review a claim.
2. Gemini requests `get_claim_details` and receives verified stored data.
3. When coverage is requested, the application validates and runs `lookup_policy_coverage` using verified claim fields.
4. When an estimate is requested, the application validates and runs `calculate_repair_estimate` using verified claim fields.
5. Tool results are returned as LangChain `ToolMessage` objects; Gemini drafts a grounded, preliminary explanation.
6. The adapter records tool name, validated arguments, execution status, duration, and error code. It does not intentionally log secrets.

The current adapter targets **single-claim** workflows and is kept separate from the existing Day 32–34 RAG generation path.

## Project files

```text
src/knowledgehub/
  claims/
    __init__.py
    schemas.py
    repository.py
    tools.py
    coverage.py
    estimation.py
  agents/
    __init__.py
    claims_assistant.py
  generation/
    model.py                 # existing cached Gemini wrapper

data/structured_data/
  claims.json
  policies.json
  coverage_rules.json
  rate_card.json

tests/unit/
  test_day35_tools.py
  test_day35_agent.py

notebooks/
  day35_demo.ipynb
```

`repository.py` reads the four existing structured-data files with cached JSON loading. The original trainer instructions mention `data/synthetic_db/rate_card.json`, but this project uses its existing `data/structured_data/rate_card.json` instead.

## Demonstrated scenario: CLM-1004

**Prompt:** “For claim CLM-1004, review its policy coverage and also provide an indicative repair estimate.”

The live demonstration invoked, in order:

1. `get_claim_details` with `CLM-1004`
2. `lookup_policy_coverage` with `POLICY-5004`, `2026-10-18`, `front_bumper`
3. `calculate_repair_estimate` with `front_bumper`, `hatchback`, `moderate`

**Observed results:**

| Field | Value |
| --- | --- |
| Claim status | `under_review` |
| Policy | `POLICY-5004` |
| Incident date | `2026-10-18` |
| Damage | `front_bumper` |
| Vehicle / severity | `hatchback` / `moderate` |
| Coverage result | `needs_review` |
| Applicable rule | `OD-ACC-001` |
| Stored claim estimate | INR 42,000 |
| Parts | INR 20,500 |
| Labour | INR 4,500 |
| Subtotal | INR 25,000 |
| Tax (18%) | INR 4,500 |
| Calculated indicative estimate | **INR 29,500** |

The stored claim estimate and calculated indicative estimate are distinct values. The assessment does not constitute claim approval.

**Unknown-claim demonstration:** `CLM-9999` returned `CLAIM_NOT_FOUND`; Gemini reported that the claim was not found, without inventing claim details or calling downstream tools.

## Running locally

From the project root, activate the existing Windows virtual environment and run:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest tests/unit/test_day35_tools.py tests/unit/test_day35_agent.py -v
python -m pytest tests/unit/ -v
```

The user reported **50 passed** for the full `tests/unit/` suite. This is a reported local test result, not an independently rerun result.

To demonstrate interactively, open `notebooks/day35_demo.ipynb` in VS Code with the project's virtual environment selected as the notebook kernel. The notebook covers claim and coverage review, the three-tool estimate, unknown-claim handling, and tool execution history. A working Gemini API configuration is required for live model calls.

## Validation and error handling

- Valid claim ID not present in data: `CLAIM_NOT_FOUND`.
- Invalid Pydantic arguments: `INVALID_ARGUMENTS` in the adapter.
- Unknown tool: `UNKNOWN_TOOL`.
- Downstream coverage or estimate requested before verified claim lookup: `CLAIM_LOOKUP_REQUIRED`.
- Unexpected tool execution failure: `TOOL_EXECUTION_ERROR`.
- Tool histories distinguish successful execution from expected business errors.
- Final answer content is normalized from LangChain content blocks to a string.

The adapter relies on Gemini to select appropriate tools. The demonstrated tool sequences succeeded, but model-driven tool selection is not a formal guarantee for every possible prompt.

## Known limitations and deferred improvements

1. **Policy status handling:** The coverage implementation checks effective/expiry dates and cancellation-effective dates, but not every possible `status` field condition. This may matter for other synthetic scenarios.
2. **Exact clause references:** `applicable_clause_ids` currently contains a policy **document ID** such as `POL-001`, not a verified clause-level identifier. The trainer explicitly requests applicable clause IDs; this remains a documented acceptance gap.
3. **Simplified coverage rules:** The engine-failure branch assumes standalone mechanical breakdown from the damage type alone. Other evidence and circumstances are not modeled.
4. **Preliminary outputs only:** Coverage requires inspection and exclusions review where applicable. Estimates use a synthetic training rate card and are not settlement authorizations.
5. **Single-claim orchestration:** The current adapter is not designed to independently validate multiple claims within one request.

These improvements were deferred to prioritize the working showcase. Do not describe the implementation as fully satisfying clause-level traceability or all policy-status edge cases.

## Day 35 completion summary

- Three deterministic Python tools implemented and manually verified.
- Gemini function-calling adapter integrated with the existing model wrapper.
- Successful two-tool and three-tool live demonstrations.
- Correct unknown-claim behavior demonstrated.
- Pydantic validation, structured errors, execution logging, and answer normalization implemented.
- **50 unit/regression tests passed**, as reported by the user.
- Day 35 demo notebook executed successfully, as reported by the user.

**Next milestone:** Day 36 can build a LangGraph claims workflow on top of these reusable tools and the existing KnowledgeHub components, without rebuilding Days 32–35.
