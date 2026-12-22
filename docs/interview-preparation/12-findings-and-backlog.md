# 12. Findings, backlog and clarification

This backlog is **proposed**, based on current source inspection. It does not change application code or assert that any issue has been exploited in a deployed service.

## Priority backlog

| Priority / area | Finding and evidence | Proposed improvement / useful verification |
|---|---|---|
| High: deployment identity | UI role picker selects either configured key; editable API destination, `streamlit_app.py` | Real identity integration, per-user authorization, fixed/allowlisted API destination |
| High: review consistency | Check/insert race and graph/SQL commit gaps, `review.submit_for_review` / `decide` | Active-review constraint, idempotency key, transactional/recoverable state design; concurrent and failure-injection tests |
| High: graph errors | `_trace_node` records error but later nodes continue and may replace status | Explicit error transitions, preserved diagnostics and end-to-end node-failure tests |
| High: routing semantics | Supervisor reverses inactive-first priority and does not branch on uncovered result | Define a decision table for coverage/readiness/missing evidence, encode final priority once, test full graph |
| High: test reproducibility | Live test inside unit folder; unconstrained dependencies; environment-sensitive API checks | Mark integration tests, lock tested dependencies and add CI with temporary stores |
| Medium: incomplete review cycle | Awaiting-information blocks resubmission without reopening | Evidence-received transition, versioned report/review cycle and audit tests |
| Medium: policy evidence alignment | Assessment searches policy/SOP corpus without exact policy-document constraint | Prefer mapped policy document plus relevant endorsements; test contradictory/wrong-policy evidence |
| Medium: citation semantics | ID membership checks do not verify every statement; specialist fields can include unsupported interpretations | Passage-level support checks and human-reviewed adversarial evaluation |
| Medium: coverage completeness | `status` not independently enforced, damage-only mechanical rule, document IDs called clauses | Clarify domain requirements, exact clause mapping and structured incident evidence |
| Medium: estimate traceability | No deductible/depreciation settlement application; output lacks rate-card version/timestamp | Preserve indicative scope or add separate validated admissible-amount calculation; include provenance |
| Medium: cache invalidation | BM25/JSON caches and recent reports lack version linkage | Explicit invalidation and corpus/rule/rate versions; consistent snapshot on submission |
| Medium: conversational behavior | Rewrite only affects retrieval; final generation sees original ambiguous question | Evaluate follow-ups and pass an appropriate standalone question or bounded context |
| Medium: resilience | Wrapper retries do not cover all provider/database paths; timeout needs live confirmation | Verify SDK behavior, central retry budgets and total request deadline |
| Medium: scale and retention | Serial graph lock; process-only sessions/caches; no retention | Profile, then shared state/durable checkpointer, bounded history, TTL and backup policy |
| Lower: optional reranking | Helper and commented dependency, no active strategy comparison | Controlled four-way benchmark before enabling it |
| Lower: observability | Manual timings/logs, no callbacks/metrics backend | Correlated request/tool/node spans with redaction; callback instrumentation if useful |
| Lower: schema/build hygiene | Runtime dependencies outside package metadata; pandas implicit; duplicate test name/import styles | Declare direct dependencies, standardize package imports and test names |
| Lower: PDF extraction quality | Fresh extraction emitted recoverable `startxref` warnings and `U+007F` list markers in three SOPs | Validate/regenerate source PDFs and test extraction normalization while preserving provenance |

## Conflicts corrected in this guide

| Earlier artifact / potential impression | Current source-grounded interpretation |
|---|---|
| `PROJECT_CONTEXT.md`: Day 35 handover, LangGraph planned | Current workflows include assessment, specialists and human review |
| Day 36 notes: six nodes / `CLM-1004` ready | Current graph has seven nodes; seeded missing evidence produces final needs-information through supervisor |
| Day 36 initial inactive-first routing described as final | Supervisor prioritizes missing items before inactive policy |
| Old handover says shortened-source reindex may retain stale chunks | `reindex_document` removes obsolete IDs; ordinary bulk indexing still does not |
| Day 39 notes say specialist fallback reasons are not differentiated | Current `_agent_output` distinguishes no passages, missing key, and exception type |
| README “fallback works without key” interpreted as complete offline RAG | Deterministic tools/specialist fallback can work; embeddings/retrieval can still fail |
| Scenario JSON mentions `search_knowledge` | No such registered tool; actual graph uses `retrieve_evidence` |
| Documents describe claim registration, image inspection, surveyor assignment | These are searchable procedures; current application does not implement those actions |
| Older Git build has custom claim storage | HEAD removed it; current claims are seeded JSON only |
| “100% valid citations” read as “100% factual answers” | Saved ID-validity metric includes abstentions and does not prove semantic support |
| Existing test totals imply a current full-suite pass | Counts belong to historical notes; fresh audit results are separately recorded |

## Questions requiring the author's clarification

These do not block use of the documentation. They identify claims source code alone cannot settle.

1. **Personal contribution and motivation:** which modules did you implement yourself, what came from training materials, and what actual difficulty or user need motivated your choices?
2. **Routing intent:** should an inactive policy always take priority, or should missing information take priority as the supervisor currently implements? Is an uncovered claim allowed to be “ready for human review” by design?
3. **Variance threshold:** why was 25% chosen? The code labels it with SOP-004, but that source text does not specify 25%.
4. **Demo baseline:** which provider model/configuration and environment do you intend to use for the interview? Defaults are known from code; live availability and performance were not assumed.
5. **Historical evaluation provenance:** what date, corpus/index version, model and dependency versions produced the saved Day 33 report? Those details are insufficiently captured for exact reproduction.
6. **Review scope:** is the missing-information endpoint intentionally terminal for the demo, or should a future evidence/reopen cycle be prioritized?
7. **Hosting scope:** is the UI restricted to a local presentation, or intended for shared access? The persona switch and editable destination need different treatment for shared use.

Do not fill these gaps with invented answers. The technical descriptions in the other guides remain usable without asserting personal intent or undocumented operational results.
