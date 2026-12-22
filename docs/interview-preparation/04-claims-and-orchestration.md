# 04. Claims tools, agents and graph orchestration

## Deterministic tools

`claims/repository.py::load_json()` caches the four structured files with `lru_cache(maxsize=4)`. Tools read these records; no tool writes the originals. This is an application convention, not a database read-only permission. Cached lists/dictionaries themselves are mutable Python objects.

`ClaimDetailsRequest` requires `CLM-` followed by four digits. `PolicyCoverageRequest` requires `POLICY-` plus four digits, a parsed date and one of nine damage types. `RepairEstimateRequest` restricts vehicle types to `hatchback`, `sedan`, `SUV` and severity to `minor`, `moderate`, `major`. These tool schemas reject extra fields.

`get_claim_details()` returns `{"ok": true, ...stored fields}` or `{"ok": false, "error_code": "CLAIM_NOT_FOUND"}`. Invalid syntax raises validation before the lookup.

### Coverage rule order

`claims/coverage.py::lookup_policy_coverage()` finds the policy and computes inclusive period validity, then cancellation effective on or before the incident. Branches execute in this order:

| Condition | Rule | Coverage result |
|---|---|---|
| Outside effective/expiry dates | `PERIOD-001` | `not_covered` |
| Incident on/after cancellation | `CANCEL-001` | `not_covered` |
| `engine_failure` | `WEAR-001` | `not_covered` |
| Third-party-only policy | `TP-OWN-001` | `not_covered` |
| Comprehensive + listed body damage | `OD-ACC-001` | `needs_review` |
| Comprehensive + theft | `THEFT-001` | `needs_review` |
| Comprehensive + fire | `FIRE-001` | `needs_review` |
| Otherwise | No matching rule | `needs_review`, no rule IDs |

Python determines branch conditions and results. `coverage_rules.json` supplies referenced rule descriptions; its human-readable `condition` strings are not interpreted by a generic rules engine. There is no deterministic `covered` result.

Returned fields include policy activity, coverage, rule IDs, explanation, exclusions checked, policy context and `assessment: preliminary`. `applicable_clause_ids` actually contains a policy **document ID**, not an exact clause identifier. Record `status` is reported but not independently used to determine activity. Engine failure is classified from damage type without analyzing accident causation.

### Estimate formula

`claims/estimation.py::calculate_repair_estimate()` uses `Decimal(str(value))`, sums parts, calculates labour, applies severity to both, adds tax, and rounds output monetary values to two decimals with `ROUND_HALF_UP`.

```text
labour_total = labour_hours × vehicle_labour_rate
subtotal = (sum(parts) + labour_total) × severity_multiplier
tax = subtotal × tax_rate
total = subtotal + tax
```

For `CLM-1004`: parts 20,500 + labour 5 × 900 = 25,000; moderate multiplier 1.0; tax 18% = 4,500; indicative total **INR 29,500**. The stored `estimated_damage_amount` is **INR 42,000**. `_build_estimate_comparison()` computes a difference of 12,500 and 42.4%, and flags absolute percentage differences of at least 25 for regular repair estimates.

The 25% threshold is an implementation constant, not a threshold specified in the inspected SOP-004 text. Deductible and IDV are displayed; deductible, depreciation and settlement limits are not applied to this total. `exceeds_idv` compares the claimed amount to positive IDV. Theft still has a numerical zero from the rate card but is labeled `total_loss_valuation_required`; fire is `inspection_allowance_only`, not a full loss valuation. The current output omits rate-card version and calculation timestamp requested by the SOP.

## Separate model-driven tool-calling assistant

`agents/claims_assistant.py` defines three `StructuredTool` objects and binds them via `llm().bind_tools(TOOLS)` in `run_claims_assistant(question, max_iterations=8)`.

1. Send system instructions and the user's question.
2. Receive model tool calls; validate through `execute_tool()` and each Pydantic schema.
3. Block coverage/estimate calls until a successful claim lookup. Replace model-proposed downstream arguments with verified claim fields.
4. Send JSON results back as `ToolMessage` with the matching tool-call ID.
5. Continue until a response without tool calls, or return the iteration-limit message.

`execute_tool()` records name, validated arguments, success/error, duration and error code. Errors include `UNKNOWN_TOOL`, `INVALID_ARGUMENTS`, `TOOL_EXECUTION_ERROR`; business errors remain structured results. The loop adds `CLAIM_LOOKUP_REQUIRED` or blocked lookup results as appropriate.

The bound is eight **model iterations**, not eight individual tool calls. The model can finish without calling a tool; prompts request tool use but the code does not verify final answer completeness. It tracks a single current claim and is best demonstrated with one claim per invocation. The adapter has no authentication wrapper of its own, no durable memory, and no explicit `retry_transient()` around its model loop.

## API assessment: fixed graph

```mermaid
flowchart TD
    START --> load_claim
    load_claim -->|lookup failed| END
    load_claim -->|claim found| check_policy
    check_policy --> retrieve_evidence
    retrieve_evidence --> calculate_estimate
    calculate_estimate --> route_assessment
    route_assessment --> supervise_specialists
    supervise_specialists --> prepare_assessment
    prepare_assessment --> END
```

`workflows/claim_assessment.py::build_graph()` registers seven nodes, wrapped by `_trace_node()`. `AssessmentState` is a `TypedDict` describing state fields; it is not a Pydantic runtime validator. Nodes return partial state updates, without list reducers: updates replace fields unless code explicitly combines them.

- `load_claim`: authoritative lookup; only explicit early-stop conditional edge.
- `check_policy`: builds arguments from stored claim fields, supports an incident-date alias, records missing inputs or validation error types.
- `retrieve_evidence`: constructs role-filtered policy/SOP-only hybrid query from damage and policy number; rechecks metadata; retains text up to 3,000 characters per passage. It does not restrict retrieval to that policy's `document_id`.
- `calculate_estimate`: validates inputs and returns indicative costs or missing-input result.
- `route_assessment`: initial status: inactive policy first, then missing evidence/coverage/estimate, otherwise ready for human review.
- `supervise_specialists`: calls the policy specialist, then evidence specialist; merges structured findings and chooses the final status.
- `prepare_assessment`: builds safe claim summary, policy result, estimate comparison, evidence excerpts (700 characters), specialist modes, missing documents versus system gaps and recommendation.

### Supervisor, delegation and final routing

`workflows/specialists.py` has separate Pydantic contracts `PolicyFindings` and `EvidenceFindings`. Both use the configured Gemini model through separate prompts and `with_structured_output(schema)`. Policy receives policy passages and authoritative coverage. Evidence receives SOP passages, claim evidence lists and known missing fields. No autonomous negotiation, dynamic worker selection, or parallel execution is implemented.

Missing API key, missing usable passages or an exception produces explicit fallback mode/reason and deterministic baseline findings. Allowed citation IDs are filtered, but the factual contents of all fields are not semantically verified. Evidence output is merged with known missing items so model output cannot erase them.

**Final status differs from initial routing:** `supervise_specialists()` chooses `needs_information` if any evidence items are missing, then `needs_review` for an inactive policy, otherwise `ready_for_human_review`. Thus missing evidence can override the earlier inactive-policy priority. It does not branch on `coverage_result == not_covered`. A ready packet can still describe a likely uncovered claim. `CLM-1004` has known missing `police_report_if_required`, so current code normally ends at `needs_information` if the workflow reaches the supervisor, despite older Day 36 notes showing ready status.

## Checkpointing and trace

`get_graph()` lazily creates a SQLite saver at `data/checkpoints/day36.sqlite` or `KNOWLEDGEHUB_CHECKPOINT_DB`. `run_assessment()` creates a fresh UUID and uses `<user_id>:<execution_id>` as thread ID, with recursion limit 12. Its optional `thread_id` argument is intentionally not used. There is no public assessment resume endpoint.

A process `RLock` serializes the entire graph invocation. The last 50 successful report entries are cached by `(user_id, execution_id)` and checked against claim ID for review submission; oldest insertion is evicted. Checkpoints persist, but this recent-result cache does not.

`_trace_node()` records duration, node name, status and small summary. It catches exceptions and records a safe code. A handled tool error can still have wrapper `status: ok` because the function returned normally. After most node failures the graph continues; later nodes can overwrite `status: error`. Do not describe tracing as fail-fast execution or a complete audit log. These are explicit wrappers, not registered LangChain callbacks.

Sources: [tools adapter](../../src/knowledgehub/agents/claims_assistant.py), [assessment graph](../../src/knowledgehub/workflows/claim_assessment.py), [specialists](../../src/knowledgehub/workflows/specialists.py), [rate card](../../data/structured_data/rate_card.json).
