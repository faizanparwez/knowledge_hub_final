# 02. Architecture and technology stack

## System architecture

This expands the diagram under **How it works** in the [root README](../../README.md), preserving its UI → API → RAG/assessment/review structure.

```mermaid
flowchart LR
    UI[Streamlit UI] -->|X-API-Key| API[FastAPI]
    API --> AUTH[Server identities and session ownership]
    API --> RAG[Hybrid RAG and answer service]
    API --> WF[LangGraph preliminary assessment]
    API --> REV[LangGraph human review]
    RAG --> MEM[In-process chat history]
    RAG --> DENSE[Dense retrieval]
    RAG --> BM[BM25 cached corpus]
    DENSE --> CHROMA[Local Chroma collection]
    BM --> CHROMA
    RAG --> GEM[Gemini]
    WF --> TOOLS[Claim lookup, coverage, estimate]
    TOOLS --> JSON[Read-only JSON records]
    WF --> RAGRET[Authorized policy and SOP retrieval]
    RAGRET --> CHROMA
    WF --> SPEC[Sequential policy and evidence specialists]
    SPEC --> GEM
    WF --> CP[Assessment SQLite checkpoints]
    REV --> RDB[Review SQLite: checkpoints, reviews, audit]
    REV -->|cache miss| WF
    NB[Separate Python / notebook assistant] --> LOOP[Gemini tool-calling loop]
    LOOP --> GEM
    LOOP --> TOOLS
    PDF[PDFs plus metadata] --> ING[Normalize and split]
    ING -->|Gemini embeddings| CHROMA
```

**Beginner explanation:** the UI is the screen, the API is the controlled entry point, Python functions check facts and calculate numbers, the search layer finds evidence, and the model helps explain it. SQLite remembers workflow/review state; JSON remains the original demonstration dataset.

**Technical explanation:** this is a modular Python application, with separately launched Streamlit and FastAPI processes and an external model provider. Modules are not independently deployed microservices. All API operations are synchronous `def` routes; the assessment executes under a process-local lock. No message queue or background job worker is implemented.

## Dependencies and purpose

Declared minimums below come from [requirements.txt](../../requirements.txt), not a resolved lockfile. Versions can change on a fresh install.

| Technology | Declared requirement | Actual use |
|---|---|---|
| Python | `>=3.11` in `pyproject.toml` | Application language; typing, Decimal, JSON, locks, SQLite |
| setuptools | `>=68` build requirement | `src` package discovery; distribution `northstar-knowledgehub`, version `1.1.0` |
| FastAPI / Uvicorn | `>=0.115` / `>=0.30` | HTTP routes, dependencies and ASGI serving |
| Pydantic | `>=2.7` | Input validation and structured specialist output |
| python-dotenv | `>=1.0` | Load local environment configuration |
| requests | `>=2.31` | Streamlit → API HTTP requests |
| Streamlit | `>=1.38` | Dashboard, chat, assessment, review and audit screens |
| pandas | Not explicitly declared | Imported by UI for DataFrames; environment currently relies on dependency availability |
| langchain / core / community / text-splitters | each `>=0.3` | Ecosystem dependency; direct imports provide documents, prompts, messages, tools, PDF loader and splitter |
| langchain-chroma / chromadb | `>=0.1` / `>=0.5` | Persistent vector storage and filtered similarity search |
| langchain-google-genai | `>=2.0` | Gemini chat, embeddings and structured output |
| langgraph / checkpoint-sqlite | `>=0.2` / `>=2.0` | State graphs, checkpoint persistence, interrupt/resume |
| pypdf | `>=4.0` | PDF text extraction via `PyPDFLoader` |
| rank-bm25 | `>=0.2.2` | Lexical ranking with `BM25Okapi` |
| pytest / httpx | `>=8.0` / `>=0.27` | Tests and FastAPI TestClient support |
| sentence-transformers | Commented `>=3.0` | Optional cross-encoder helper only |
| Jupyter / langchain-experimental | Not declared | Notebook exploration, including `SemanticChunker`; not the runtime pipeline |

`generation/model.py::llm()` defaults to the configured string `gemini-3.5-flash-lite`; specialists use the same default through their own constructor. `ingestion/indexer.py` sets `models/gemini-embedding-001`. These are **source configuration values**, not a verification of current provider availability or model properties. The code requests temperature zero; it does not prove deterministic model output.

## Important files and responsibilities

All source rows below are under `src/knowledgehub/`.

| Path | Responsibility / useful entry point |
|---|---|
| `api/app.py` | Identity dependency, schemas, 12 application routes, session registry |
| `streamlit_app.py` | All UI screens, `api()`, `assessment_view()`, caching and role switching |
| `claims/repository.py`, `tools.py` | Cached JSON reads; `get_claim_details()` |
| `claims/schemas.py` | IDs, date parsing, enum-like Literals, reject extra tool fields |
| `claims/coverage.py`, `estimation.py` | Deterministic rule ordering and Decimal rate-card arithmetic |
| `agents/claims_assistant.py` | Tool definitions, validation/execution, bounded model loop |
| `workflows/claim_assessment.py` | Typed state, nodes, report, trace, checkpoint graph, recent-result cache |
| `workflows/specialists.py` | Structured findings, specialist prompts, fallback and coordinator |
| `workflows/review.py` | DDL, decision contract, review graph, transitions and audit |
| `ingestion/metadata.py`, `loaders.py` | Metadata validation and PDF loading/failure collection |
| `ingestion/normalizer.py`, `chunking.py`, `indexer.py` | Text cleanup, recursive splitting, embeddings/upserts/reindex |
| `retrieval/dense.py`, `bm25.py`, `hybrid.py`, `reranker.py` | Retrieval strategies, RRF and optional reranking |
| `generation/model.py`, `prompts.py`, `service.py` | Cached chat model, grounded prompt and complete Q&A pipeline |
| `conversation/memory.py`, `contextualizer.py` | User/session history and follow-up query rewrite |
| `security/filters.py` | Access matrix and metadata checks |
| `reliability.py` | Transient classification, bounded retry/backoff |
| `evaluation/evaluate.py`, `faithfulness.py` | Retrieval/generation metrics and model judge |

Outside source: `scripts/ingest_all.py::run_ingestion()` is the ingestion entry point; `data/` provides fixture and corpus inputs; `tests/` verifies selected contracts; `notebooks/` demonstrates earlier increments; `docs/` preserves the training record. See [setup](10-setup-and-operations.md) for configuration files.

## Design decisions and alternatives

| Choice | Evidence and rationale | Alternative / tradeoff |
|---|---|---|
| PDF-only primary corpus | Verified in `data/README.md` and `load_documents`; avoids indexing TXT duplicates | Multi-format ingestion needs explicit identity/deduplication |
| Recursive 500/50 split | Verified baseline in `docs/DAY 32 README.md`; predictable size without semantic-boundary embedding calls | Semantic chunking explored in notebooks; additional embedding cost and variable boundaries |
| Separate Python tools from model interpretation | Verified prompts/comments and tool contracts | Fully model-driven decisions are harder to reproduce; a fuller rules engine would support more cases |
| Reuse recent assessment on submit | Explicit comment in `submit_for_review`: avoid duplicate LLM latency and divergent reports | Durable result cache would survive restart; current cache is memory-only |
| SQLite for checkpoints/review | Implementation verified; local simplicity is inferred rationale | Shared transactional database/checkpointer for multi-process deployment |
| Streamlit UI | Implementation verified; fast Python-based prototyping is inferred rationale | Separate frontend offers more UI control but requires another client stack |
| RRF hybrid retrieval | Implementation verified; combines ranking signals without score calibration (inferred rationale) | Dense alone had higher recall in the saved report; hybrid is not universally better |

There are no ADRs proving all personal design motivations. Describe inferred reasons as “a benefit of this choice,” not “we benchmarked and proved this was best.”
