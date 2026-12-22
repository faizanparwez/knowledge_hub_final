# 08. Interview showcase: prompts and observable evidence

## Prepare the demonstration

Follow [setup](10-setup-and-operations.md), verify the corpus is indexed, and start API/UI. Do not show `.env` or credential headers on screen. A configured-key indicator is not proof of a successful provider call. Inspect actual `llm`/`fallback` modes.

Use **Knowledge Assistant** for document questions. Use **Preliminary Assessment** buttons for the fixed graph. Use the separate Python adapter for model-selected tool calls; asking the knowledge chat to calculate a claim does not invoke that adapter.

The steps below are a proposed presentation sequence. They are not claims that every live model response has been reproduced during this audit.

## 1. Supervisor, routing and delegation

**UI:** Claims Officer → Preliminary Assessment → `CLM-1004` → Run assessment.

**Narration:** “The API starts a fixed seven-node graph. Python verifies coverage and calculates the rate-card estimate. A coordinator then calls two prompt-specialized workers sequentially and merges their findings without changing those authoritative tool results.”

Show the trace, `policy_result.rule_ids`, `coverage_result`, `estimate.total`, `specialist_modes`, missing information and citations. Expected deterministic values: `OD-ACC-001`, coverage `needs_review`, total 29,500, stored amount 42,000, variance 42.4%. Known missing `police_report_if_required` drives final `needs_information` when the supervisor completes. Generated notes and retrieved chunks can vary.

Other seeded cases demonstrate distinct facts:

| Claim | Show | Guaranteed from deterministic input/tool code versus variable workflow result |
|---|---|---|
| `CLM-1002` | Third-party-only own damage | `TP-OWN-001`, `not_covered`; final readiness depends on evidence |
| `CLM-1005` | Expired policy | `PERIOD-001`, inactive; known missing schedule can make final status `needs_information` |
| `CLM-1007` | Cancellation | `CANCEL-001`, inactive; supervisor can prioritize missing evidence |
| `CLM-1008` | Theft | `THEFT-001`; `total_loss_valuation_required`, missing police report and keys information |
| `CLM-1010` | Fire | `FIRE-001`; inspection allowance only, missing authority report and inspection findings |

Do not promise all cases have a particular final status regardless of retrieval/model conditions. Sources: `claims/coverage.py`, structured JSON, `supervise_specialists()`.

## 2. Model-driven tool calling and tool failure

In a configured Python/notebook environment, call the adapter directly:

```python
from knowledgehub.agents.claims_assistant import run_claims_assistant

result = run_claims_assistant(
    "Review claim CLM-1004. Check policy coverage and calculate an indicative "
    "repair estimate. Distinguish its stored estimate from the calculated total."
)
print(result["answer"])
print(result["tool_history"])
```

Expected demonstration: model requests claim lookup before coverage and estimate. Inspect actual history; prompts encourage this, but exact call selection/order is model-dependent. Explain `bind_tools`, validated arguments and matching `ToolMessage.tool_call_id`.

Use “Review claim CLM-9999 and estimate the repair cost” to illustrate unknown-claim handling. For a deterministic demonstration independent of model behavior:

```python
from knowledgehub.agents.claims_assistant import execute_tool

print(execute_tool("get_claim_details", {"claim_id": "CLM-9999"}))
print(execute_tool("get_claim_details", {"claim_id": "INVALID"}))
print(execute_tool("not_a_registered_tool", {}))
```

Expected error codes: `CLAIM_NOT_FOUND`, `INVALID_ARGUMENTS`, `UNKNOWN_TOOL`. Show `test_downstream_tool_blocked_before_claim_lookup` in `tests/unit/test_day35_agent.py` to prove the guard when a mocked model attempts coverage first. Do not describe model compliance alone as a deterministic guardrail.

## 3. RAG, citations and abstention

In Knowledge Assistant, use these prompts:

| Prompt | What to inspect |
|---|---|
| “What documents are required when registering a new motor claim?” | SOP-001 evidence, exact returned chunk IDs and page labels |
| “Does third-party-only cover damage to the policyholder's own vehicle?” | POL-002 passage; answer must stay within source wording |
| “What are the steps for validating a repair estimate?” | SOP-004; describing this procedure does not execute every SOP step |
| “What is Northstar's official towing reimbursement limit for electric vehicles?” | Golden Q19; expected abstention because corpus lacks the limit |
| “Which named surveyor is assigned to claim CLM-1004?” | Golden Q20; no supported named assignment |

Open Source excerpts and compare answer claims with the actual passages. Say: “The code rejects unknown citation IDs, but a valid ID alone does not establish factual support.” Do not memorize invented exact chunk IDs; inspect the current index.

## 4. Role filtering

Ask “Summarize historical theft claim HIST-004” as reviewer and officer. Reviewer may cite historical excerpts; officer must not receive historical chunks. The officer can still receive shared policy/SOP text for a general answer, so a 403 or complete abstention is **not guaranteed** for unrestricted source selection.

For a precise boundary test, query with `source_types: ["historical_claim"]` through the API using each role's own session. The officer has no permitted matching documents; reviewer has access. This is covered by the live test `test_restricted_retrieval_live`.

## 5. Memory and callbacks

Start a fresh chat and ask:

1. “What documents are needed for a theft claim?”
2. “What if the authority report is missing?”
3. “Does that mean the claim is approved?”

Inspect `rewritten_query` and contextualized-query display. Explain user/session isolation and the six-message rewrite window. New session or role switching should not reuse another session's messages; backend restart loses sessions. Follow-up language can vary and has no dedicated quality score.

**Callbacks question:** show `_trace_node()` and `execute_tool()`. Explain that these manually record timing/status; no LangChain `BaseCallbackHandler` or callback manager is registered. A callback framework would be a future observability improvement, not something demonstrated by the current spinner or trace table.

## 6. Checkpointing, human review and audit

Submit the current officer assessment. Record the returned review ID. Switch to reviewer, refresh the pending queue and inspect the stored preliminary report. Choose one decision:

- Approve → `approved_for_progression`, preserving original recommendation.
- Override → provide reason and replacement recommendation, resulting in `overridden`.
- Request more information → provide missing items, resulting in `open_awaiting_information`.

Use different claims/reviews to show all branches. A decided review cannot be decided twice. A claim awaiting information cannot currently be reopened/resubmitted. Open Audit Timeline to show `submit` and decision events. Original fixture status remains unchanged.

For a persistence demonstration, submit a review, restart the backend using the same database path, then refresh the reviewer queue and decide it. This is a suggested live check; the shipped tests prove pause/resume in-process and audit persistence across connections, not a full process-crash recovery suite. Chat sessions will need recreation after restart.

## 7. Failure/retry and evaluation evidence

Use `python -m pytest tests/unit/test_day39_reliability.py -v` to demonstrate timeout-then-success, exhausted retries and nonretryable validation errors without intentionally disrupting a provider. Show a specialist's fallback reason only if actually returned. Removing a key can also affect embeddings, so it is not a reliable way to isolate generation fallback.

Open `data/evaluation/rag_golden_questions.json` and the saved report. Explain recall, reciprocal rank, citation-ID validity, abstention and faithfulness with [evaluation guidance](09-testing-and-evaluation.md). Label all saved scores historical; do not call them fresh interview-session measurements.
