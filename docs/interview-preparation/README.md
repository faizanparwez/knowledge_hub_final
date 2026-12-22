# Knowledge Hub: interview preparation

This guide describes the source at commit `8b6d7df` (`Third build`, 2026-12-21). The application root is `knowledge_hub_final/`; paths in prose are relative to that root. Prepared on 2026-12-21. Application code was not changed.

**One-sentence description:** Knowledge Hub is a synthetic motor-insurance knowledge assistant and preliminary claims workbench that combines authorized document retrieval, deterministic coverage and cost tools, bounded AI interpretation, and persistent human review.

## Reading order

| Guide | What to learn |
|---|---|
| [01 Discovery and scope](01-discovery-and-scope.md) | Problem, objectives, inventory, implemented versus incomplete features, Git evidence |
| [02 Architecture and stack](02-architecture-and-stack.md) | System diagrams, dependencies, source map, design tradeoffs |
| [03 Retrieval and conversation](03-retrieval-and-conversation.md) | Ingestion, dense/BM25/RRF, citations, memory and grounding |
| [04 Claims and orchestration](04-claims-and-orchestration.md) | Coverage, money calculation, tool calling, supervisor, routing, checkpoints |
| [05 Data and human review](05-data-and-human-review.md) | JSON relationships, SQLite schemas, interrupt/resume and audit |
| [06 API and frontend](06-api-and-frontend.md) | All application endpoints, payloads, errors, Streamlit state |
| [07 Security and reliability](07-security-and-reliability.md) | Authorization, failure behavior, limitations, performance |
| [08 Showcase prompts](08-showcase-prompts.md) | A repeatable interview demonstration with expected evidence |
| [09 Testing and evaluation](09-testing-and-evaluation.md) | Pytest, golden datasets, saved metrics and verification limits |
| [10 Setup and operations](10-setup-and-operations.md) | Local runbook, environment variables, deployment boundaries |
| [11 Interview questions](11-interview-questions.md) | Presentation, concepts, defensible achievements, code walkthrough |
| [12 Findings and backlog](12-findings-and-backlog.md) | Prioritized improvements, documentation conflicts, clarification questions |

## Evidence conventions

- **Implemented:** inspected executable code provides this behavior; this does not automatically mean a live service was exercised.
- **Partial:** some code exists, but the full feature or its verification is incomplete.
- **Historical:** saved reports, notebooks or earlier notes; not a fresh measurement.
- **Proposed:** a future improvement, not a current capability.
- **Verified decision:** a choice stated in source comments or project notes and consistent with code. **Inferred rationale:** a plausible engineering explanation, not a claim about the author's personal motivation.

Use current source over older day-by-day notes. The final [verification record](09-testing-and-evaluation.md#documentation-verification-record) states what was actually checked. No throughput, accuracy guarantee, production deployment, or business impact is claimed.

**Fresh verification:** 75 tests passed; one live retrieval test was excluded. Local PDF loading produced 19 documents and 38 chunks. Live Gemini behavior and new evaluation scores were not measured. Existing application files remained unchanged.

## Five boundaries to memorize

1. A coverage result, an assessment workflow status, a review status, and the original claim status are different fields.
2. The Streamlit/API assessment uses a fixed graph. `run_claims_assistant()` is a separate model-driven tool loop, not the knowledge-chat backend.
3. The supervisor calls two specialists sequentially. It does not dynamically select agents or run them in parallel.
4. Citations are checked against retrieved chunk IDs. This does not prove that every answer statement follows from the cited text.
5. Human `approve` means `approved_for_progression`; original JSON claims are not updated and no settlement is executed.
