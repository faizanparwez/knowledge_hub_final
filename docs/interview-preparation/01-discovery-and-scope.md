# 01. Discovery, problem and scope

## Problem and objective

Motor-claim preparation needs both document interpretation and exact structured checks. A policy describes conditions; a policy record supplies incident-period facts; a rate card supplies arithmetic inputs. Knowledge Hub demonstrates bringing those sources together while retaining human responsibility.

The implemented objectives are grounded Q&A over policy/SOP documents, restricted access to historical cases, deterministic preliminary coverage and repair estimates, visible supporting evidence, and a persistent reviewer decision trail. See [root README](../../README.md), [dataset explanation](../../data/README.md), `claims/coverage.py::lookup_policy_coverage`, and `workflows/review.py::decide` under `src/knowledgehub/`.

**Inferred motivation:** separating these responsibilities makes answers easier to inspect and calculations easier to reproduce than asking a model to produce a complete claim decision. The repository does not establish the author's personal motivation, stakeholder interviews, measured time savings, or production users.

## Plausible real-world uses, bounded by this implementation

| Use | Current demonstration | Boundary |
|---|---|---|
| Operational knowledge lookup | Ask which documents or inspection steps an SOP describes | Explains a procedure; does not execute registration or assign a surveyor |
| Preliminary claim preparation | Select a stored claim, inspect coverage, costs, missing evidence and excerpts | Ten synthetic read-only claims; no claimant intake or uploads |
| Reviewer workbench | Inspect submitted reports and record a decision | Progression decision only; no payment or settlement |
| Role-aware historical learning | Reviewer searches historical examples | Examples do not become binding policy rules |

## Discovery inventory

- `src/knowledgehub/`: ingestion, retrieval, generation, conversation, security, claims, agents, workflows, evaluation, API and Streamlit UI. Package `__init__.py` files contain no additional implementation.
- `data/structured_data/`: 10 claims, 10 policies, seven coverage-rule entries, one rate card with nine damage types.
- `data/metadata/document_metadata.json`: 19 logical documents: six policies, five SOPs, eight historical summaries. Policies/SOPs are `shared`; histories are `claims_reviewer`.
- `data/rag_documents/`: PDF originals and matching TXT inspection mirrors. The loader ingests PDFs only.
- `data/evaluation/`: 20 golden RAG questions, seven tool cases, saved three-strategy evaluation report.
- `data/agent_scenarios/claim_workflow_scenarios.json`: eight workflow scenarios. These are reference expectations, not an executed scenario runner.
- `tests/`: deterministic checks, mocked agent/API checks, local PDF tests, SQLite review tests, and live index tests.
- `notebooks/`: 11 exploration/demo notebooks covering Days 32–36, including chunking comparisons. Notebook code is historical exploration, not an API dependency.
- `.streamlit/config.toml`, `.env.example`, `.gitignore`, `pyproject.toml`, `requirements.txt`, `reset_demo.ps1`: inspected configuration/build/operations files.
- `docs/` and `PROJECT_CONTEXT.md`: historical scope and design notes, checked against current implementation.

## Feature status

| Capability | Status | Evidence and qualification |
|---|---|---|
| PDF normalization, chunking, embeddings and persistence | Implemented | `ingestion/`, `scripts/ingest_all.py`; character chunks, not token chunks |
| Dense/BM25/hybrid retrieval | Implemented | `retrieval/`; API chooses hybrid |
| Grounded answer and citation-ID validation | Implemented | `generation/service.py::answer_question`; no semantic citation proof |
| Role filters and user-scoped sessions | Implemented demo scope | `security/filters.py`, `api/app.py`; static server-side API keys |
| Follow-up query rewriting | Implemented | `conversation/contextualizer.py`; rewrite is used for retrieval |
| Three deterministic tools | Implemented | `claims/`; no write tool |
| Gemini tool calling | Implemented separate adapter | `agents/claims_assistant.py`; callable from Python/notebook, no public agent endpoint |
| Assessment graph and node traces | Implemented | `workflows/claim_assessment.py`; seven sequential nodes |
| Policy/evidence specialists | Implemented bounded coordination | `workflows/specialists.py`; same configured model, distinct prompts, fallback |
| Durable review, three decisions, audit | Implemented | `workflows/review.py`; separate graph with interrupt/resume |
| Complete missing-information cycle | Partial | Decision recorded; no evidence-received/reopen path |
| Cross-encoder reranking | Partial/optional | Helper exists; dependency commented out; absent from evaluator strategies/API |
| Reliability hardening | Partial | Selected LLM calls have retry/fallback; no global request deadline |
| LangChain callback instrumentation | Not found | Uses explicit timing wrapper and Python logging instead |
| Relationship knowledge graph, MCP, ADK, streaming | Not implemented | Day 34/39 notes explicitly defer/skip these; no runtime implementations |
| Registration, surveyor assignment, settlement | Not implemented | Documents describe processes but endpoints do not implement them |

## Git evidence and discovery limits

The surrounding `knowledge_hub/` directory has an empty Git repository. The actual project has its own repository at `knowledge_hub_final/.git`.

Two local commits were available: `24fc493` (2026-12-20, `second build`) and `8b6d7df` (2026-12-21, `Third build`). The latter adds packaging, theme, expanded UI and Phase 1 tests, and removes `claims/claim_store.py` and tracked runtime database files. This confirms that custom claim creation from the older build is not a current feature. Commit names do not establish why each individual implementation choice was made.

Older notebooks and documents describe intermediate states: six assessment nodes before specialists, older test totals, and a handover where LangGraph was still planned. Treat them as development history. Runtime databases were not mined for private conversation/report contents; credentials and notebook outputs were not copied into this guide.
