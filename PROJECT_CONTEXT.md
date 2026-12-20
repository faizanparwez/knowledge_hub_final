# KnowledgeHub | Project Context and Handover (through Day 35)

**Project:** Northstar Assurance synthetic motor-insurance knowledge and claims-assistance application  
**Repository:** `knowledge_hub`  
**Checkpoint:** **Day 35 complete for demonstration scope**; next increment **Day 36: LangGraph preliminary claims assessment**.  
**Updated:** December 11, 2026  
**Evidence:** Prior `PROJECT_CONTEXT.md`, Day 35 implementation discussion, reported local tests and live demo. This is a handover snapshot, **not a fresh code audit**.

## 1. Working conventions

- Continue the **same codebase incrementally** through Days 32–40. Do not rebuild completed days or casually rewrite working modules.
- Prefer reusable Python services and typed contracts; separate deterministic business logic from Gemini, LangGraph, MCP and API adapters.
- Local development: **Windows, VS Code, Python virtual environment (`.venv`), Jupyter notebooks**; not Conda.
- User currently prefers **implementation-first, end-to-end batches** when time-constrained, then targeted explanations and troubleshooting. Avoid unnecessary repetitive checkpoints.
- Keep the main README brief by day, and maintain a detailed day-specific README plus this context handover.
- Never commit `.env`, API keys, or credentials. Before editing existing files, inspect their actual contents.
- **Do not implement a knowledge graph**: trainer clarified it is not required; Day 34 relationship-graph work was intentionally skipped.

## 2. Runtime and architecture baseline

- Python, LangChain, Google Gemini, ChromaDB, FastAPI, Pytest, Jupyter; **LangGraph planned for Day 36**.
- Embeddings: `models/gemini-embedding-001`; persistent Chroma collection `knowledgehub_claims` in `storage/chroma_db`.
- Day 32 chunking: `RecursiveCharacterTextSplitter`, 500 characters, 50 overlap.
- Gemini model in `src/knowledgehub/generation/model.py`: cached `ChatGoogleGenerativeAI`, model from `KNOWLEDGEHUB_CHAT_MODEL` defaulting to `gemini-3.5-flash-lite`, `temperature=0`. Local run emitted a benign warning that this model ignores the temperature setting.
- Gemini key via supported `GOOGLE_API_KEY` / `GEMINI_API_KEY` environment configuration.
- Day 34 development auth uses `OFFICER_API_KEY` / `REVIEWER_API_KEY` and `X-API-Key` headers. These are development-only, not production identity management.

## 3. Milestones completed or deferred

### Day 32 | Ingestion and indexing: complete

- Metadata-driven PDF ingestion: validate metadata, load/normalize, chunk, embed and persist in Chroma.
- **19 logical documents:** 6 policies, 5 SOPs, 8 historical claim summaries; **38 chunks**, zero reported ingestion failures.
- Chunk provenance and business metadata retained; duplicate-safe ingestion, collection reopening and individual-document reindexing demonstrated.
- **17 tests passed** in recorded local run.
- Core: `src/knowledgehub/ingestion/{metadata,loaders,normalizer,chunking,indexer}.py`, `scripts/ingest_all.py`.
- Known gaps: PDF-only production ingestion; reindexing not fully atomic; shortened source may leave stale chunks; some source records lack effective dates; integration requires collection and Gemini key.

### Day 33 | Grounded RAG and evaluation: functional, with deferred items

- Dense, BM25 and hybrid retrieval with reciprocal-rank fusion (`k=60`), grounded Gemini generation, citation-ID validation and abstention.
- Trainer golden set: `data/evaluation/rag_golden_questions.json` with 20 questions (18 answerable, 2 unanswerable).
- Recorded dense / BM25 / hybrid results:
  - Recall@5: **97.22% / 88.89% / 91.67%**
  - MRR: **86.57% / 84.44% / 91.67%**
  - Citation-ID validity: **100% / 100% / 100%**
  - Abstention accuracy: **90% / 100% / 95%**
  - Gemini-judge faithfulness: **84.21% / 66.67% / 83.33%**
- **4 Day 33 unit tests passed** in recorded run.
- Core: `retrieval/{dense,bm25,hybrid,reranker}.py`, `generation/{prompts,service}.py`, `evaluation/{evaluate,faithfulness}.py`, `api/app.py`.
- **Deferred:** cross-encoder model download/execution and four-way comparison (Hugging Face connectivity issue), stronger passage-level citation checking, endpoint integration, invalid source-type validation. Do not claim cross-encoder evaluation completed.

### Day 34 | Authorization and conversational RAG: complete for scoped demo

- Role-aware retrieval with fail-closed filters and generation-time metadata recheck in `security/filters.py`.
- Memory keyed by `(user_id, session_id)` in `conversation/memory.py`; follow-up rewriting in `conversation/contextualizer.py`.
- Roles: `claims_officer` and `claims_reviewer`; development identities `officer_001` and `reviewer_001`. Reviewer has broader access; cross-user sessions denied.
- Collection at recorded checkpoint: **38 chunks**, **25 shared** and **13 claims_reviewer**.
- Three-turn follow-up demo succeeded; **9 acceptance tests passed**.
- Existing endpoints: `POST /knowledge/session`, `POST /knowledge/query` (inspect live schemas before changes).
- **Intentionally skipped:** relationship knowledge graph and graph-assisted query expansion; trainer stated graph not required.
- Gaps: development-only authentication, non-durable in-process session memory, rewrite quality not independently scored, cross-encoder still unavailable.

### Day 35 | Gemini function calling and three claims tools: COMPLETE FOR DEMO

**Objective:** Gemini retrieves authoritative synthetic claim data and invokes deterministic Python coverage and estimate tools rather than inventing facts or deciding coverage itself.

**Data files (actual project paths):**

```text
data/structured_data/
  claims.json          # list of synthetic claims
  policies.json        # list of synthetic policies
  coverage_rules.json  # dict with rule_set_id, rules, implementation_note
  rate_card.json       # dict with damage_types, labour rates, severity, tax
```

The trainer instructions mention `data/synthetic_db/rate_card.json`, but the existing repository uses **`data/structured_data/rate_card.json`**. Do not duplicate or move the data without a reason.

**Added modules:**

```text
src/knowledgehub/claims/
  __init__.py
  schemas.py          # Pydantic input models
  repository.py       # cached JSON loaders
  tools.py            # get_claim_details
  coverage.py         # lookup_policy_coverage, deterministic rules
  estimation.py       # calculate_repair_estimate, Decimal arithmetic
src/knowledgehub/agents/
  __init__.py
  claims_assistant.py # StructuredTool declarations + Gemini loop

tests/unit/
  test_day35_tools.py
  test_day35_agent.py
notebooks/
  day35_demo.ipynb
```

**Tool contracts:**

1. `get_claim_details(claim_id: str)` retrieves a stored claim, returns `{"ok": false, "error_code": "CLAIM_NOT_FOUND"}` for a well-formed unknown ID.
2. `lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str)` checks policy period, cancellation, third-party-only exclusions and damage-specific deterministic rules; returns `policy_active_on_date`, `coverage_result`, rule IDs, exclusions checked, explanation, preliminary assessment.
3. `calculate_repair_estimate(damage_type: str, vehicle_type: str, severity: str)` uses rate card parts, labour, severity multiplier and tax, returning line items and indicative INR total. Identical inputs return identical values.

**Adapter:** Uses existing `generation/model.py` `llm().bind_tools(TOOLS)` and LangChain `StructuredTool`; validates Pydantic arguments, executes tools, sends `ToolMessage` results back to Gemini, and returns normalized answer text plus `tool_history`. The final version separates `execute_tool` from `run_claims_assistant`, checks successful claim lookup before downstream tools, uses verified claim fields, and logs tool name, validated arguments, status, duration and error code. It is **single-claim scoped**.

**Live demonstration confirmed:**

- Prompt to review `CLM-1004` and coverage: `get_claim_details` then `lookup_policy_coverage`, both successful.
- Prompt to review coverage **and** estimate: `get_claim_details` -> `lookup_policy_coverage` -> `calculate_repair_estimate`, all successful.
- `CLM-1004`: status `under_review`, policy `POLICY-5004`, incident `2026-10-18`, `front_bumper`, `hatchback`, `moderate`.
- Coverage: **`needs_review`**, rule `OD-ACC-001`, not approval.
- Stored claim estimate: **INR 42,000**. Calculated indicative estimate: **INR 29,500** (parts 20,500 + labour 4,500 = 25,000; tax 18% = 4,500). Distinguish these two amounts.
- Unknown `CLM-9999`: `CLAIM_NOT_FOUND`; Gemini did not invent details or invoke downstream tools.
- Model returned structured text blocks initially; `extract_text` normalizes final answer to `str`.
- **14 Day 35 deterministic-tool tests passed** at an earlier checkpoint. After adapter tests, user ran `python -m pytest tests/unit/ -v` and reported **50 passed**. Day 35 demo notebook subsequently executed successfully. These are **user-reported local results**, not an independent fresh run.

**Error codes:** `CLAIM_NOT_FOUND`, `POLICY_NOT_FOUND`, `INVALID_ARGUMENTS`, `UNKNOWN_TOOL`, `CLAIM_LOOKUP_REQUIRED`, `TOOL_EXECUTION_ERROR`; check live code for exact handling.

**Deferred by explicit user choice for showcase:**

1. `coverage.py` does not fully incorporate every possible policy `status` field condition; period/cancellation checks exist.
2. `applicable_clause_ids` currently contains a policy **document ID** (e.g. `POL-001`), **not an exact clause ID**. Trainer explicitly requested clause IDs, so this is a known acceptance gap.
3. Engine failure is treated as standalone mechanical breakdown based on damage type, without richer incident evidence.
4. Gemini tool selection is model-driven and demonstrated, not guaranteed for every prompt; adapter is single-claim scoped.

**Day 35 is frozen for demonstration scope**; do not silently claim full compliance with deferred coverage/traceability requirements. Detailed documentation: `DAY35_README.md` (place in project's chosen day-specific docs location, e.g. `docs/day35/README.md`).

## 4. Relevant repository layout

```text
knowledge_hub/
  data/
    rag_documents/{policies,sops,historical_claims}/
    metadata/{dataset_manifest.json,document_metadata.json}
    evaluation/{rag_golden_questions.json,day33_report.json,tool_test_cases.json}
    agent_scenarios/claim_workflow_scenarios.json
    structured_data/{claims.json,policies.json,coverage_rules.json,rate_card.json}
  notebooks/{day32_demo.ipynb,day33_demo_clean.ipynb,day34_demo.ipynb,day35_demo.ipynb}
  src/knowledgehub/
    ingestion/{metadata,loaders,normalizer,chunking,indexer}.py
    retrieval/{dense,bm25,hybrid,reranker}.py
    generation/{model,prompts,service}.py
    evaluation/{evaluate,faithfulness}.py
    security/filters.py
    conversation/{memory,contextualizer}.py
    claims/{schemas,repository,tools,coverage,estimation}.py
    agents/claims_assistant.py
    api/app.py
  scripts/ingest_all.py
  storage/chroma_db/
  tests/unit/...
  README.md
  requirements.txt
```

This is a handover layout, not a complete filesystem inventory. Inspect actual code and dependency pins before editing.

## 5. Roadmap and dependencies, Days 36–40

| Day | Goal | Reuse / key design decisions |
| --- | --- | --- |
| **36 (next)** | LangGraph preliminary claims assessment | Reuse Day 35 deterministic tools, Day 33 retrieval and Day 34 role filters. Typed graph state, separately tested nodes, routing, checkpoint persistence, execution trace, `POST /claims/{claim_id}/preliminary-assessment`. **LangGraph workflow is not the skipped knowledge relationship graph.** |
| 37 | Specialists and human review | Use Day 36 graph/checkpointer and Day 34 identity/session isolation. Specialist typed outputs, pause/resume, persisted review/audit; preserve AI recommendation separately from human decision. |
| 38 | MCP server/client and bounded research | Wrap existing Day 35 services and secured Day 33/34 retrieval; typed schemas, role checks, structured errors; max five tool invocations. |
| 39 | Reliability, streaming, ADK comparison | Timeouts, max two transient retries, idempotent review creation, safe progress events, narrow ADK proof of concept. |
| 40 | End-to-end release and evaluation | Regression suite, audit, Docker/config/readiness, architecture and final demo; disclose deferred Day 33–35 acceptance items. |

### Cross-cutting contracts

- Claim/policy fields: claim ID, policy number, incident date, damage type, vehicle type, severity, and stable error codes across Days 35–38.
- Secured retrieval: role-filtered service returning chunk text, `chunk_id`, `document_id`, source type, citations and provenance; reuse in RAG/graph/MCP.
- Graph persistence: distinguish `execution_id`/checkpoint thread, `claim_id`, `case_id`, `review_id`, and conversational `(user_id, session_id)`.
- Human decisions: AI recommendations remain preliminary; no autonomous settlement. Persist human review and audit separately.
- Observability: structured errors/status, bounded execution, sanitized logs, no secrets.
- Rerun retrieval/answer benchmarks after model, prompt, chunking or retrieval changes; preserve baseline metrics.

## 6. Day 36 start-of-chat instructions

1. Attach **this updated context file** and the **Day 36 trainer instructions**.
2. Provide current relevant code or folder tree, especially `claims_assistant.py`, Day 35 tools/schemas, `api/app.py`, `security/filters.py`, retrieval service and dependency file when integration requires them.
3. **Build on the existing Day 35 implementation**, not a new mock claims database or a rewrite of Days 32–34.
4. Prefer an implementation-first end-to-end batch when feasible, then run tests and inspect actual failures; avoid asking for already established details.
5. Preserve current API/session behavior. Add Day 36 routes rather than replacing the central FastAPI app.
6. Reuse existing role-aware retrieval; do not bypass security in graph nodes.
7. Keep deferred Day 33 cross-encoder, Day 34 relationship graph, and Day 35 exact clause/status enhancements out of scope unless the new trainer specification truly requires them.
8. At completion, record files changed, test counts, demo evidence, new interfaces, known limitations, and update the detailed README and this context.

## 7. Suggested opening prompt for a new chat

> We are continuing KnowledgeHub incrementally with **Day 36**. Read the attached updated `PROJECT_CONTEXT_UPDATED.md` and Day 36 specification. Days 32–35 are already implemented for their documented scopes; Day 35 has three deterministic claims tools, a Gemini function-calling adapter, a successful demo and 50 passing unit tests. Please preserve existing code and security behavior, inspect any files you need, and implement Day 36 on top of the existing project. Do not implement a knowledge relationship graph or redo completed days. Prefer an implementation-first approach and clearly distinguish verified facts from assumptions.
