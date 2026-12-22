# 03. Ingestion, RAG, citations and memory

## Ingestion lifecycle

`scripts/ingest_all.py::run_ingestion()` loads dotenv, calls `load_documents()`, `normalise_documents()`, `chunk_documents(500, 50)`, `index_documents()`, then `get_ingestion_report()`.

1. `ingestion/metadata.py::load_metadata()` requires a JSON list. `validate_metadata()` requires nonempty strings for document ID, source type, title, version, department and access level. It does not validate these against enums. Optional effective date is checked as a nonempty string, not parsed as a date here.
2. `load_documents()` resolves each metadata `file_pdf` under `data/`, uses `PyPDFLoader`, preserves page/source provenance, adds business metadata and drops `None` metadata values for Chroma. Per-document exceptions become failure records. It neither ingests TXT mirrors nor performs OCR.
3. `normalise_documents()` standardizes line endings, strips trailing line whitespace, preserves paragraphs, copies metadata and rejects empty pages. A mixed PDF containing an empty page can therefore fail normalization even if the loader accepted other readable pages.
4. `chunk_documents()` uses `RecursiveCharacterTextSplitter` with 500 **characters** and 50 overlap. Recursive boundaries mean overlap is not a guarantee of exactly 50 characters for every pair.
5. `index_documents()` numbers chunks per document as `{document_id}-chunk-{index}` and calls `Chroma.add_documents` using those IDs. Collection: `knowledgehub_claims`; directory: `storage/chroma_db`.

**Why provenance matters:** after splitting a PDF into smaller passages, each passage still needs its document/page/access information so it can be filtered and cited.

### Updates and limitations

`reindex_document()` loads and prepares replacements, embeds before modification, upserts new chunks, then deletes obsolete IDs. This protects old data against an embedding failure before upsert and handles a shortened document. Upsert plus delete is not an atomic transaction. It uses private Chroma adapter attributes (`_embedding_function`, `_collection`), which increases version sensitivity.

Ordinary `index_documents()` does not delete leftover tail chunks when content shrinks. Stable IDs are position-based, not content-addressed: changing segmentation can change what an old citation refers to. `bm25.corpus()` caches records without automatic invalidation after reindexing. Restart the process or explicitly clear that cache during a controlled update.

## Retrieval algorithms

| Stage | How the code works | Useful explanation |
|---|---|---|
| Dense | `dense_retrieve()` applies access/source/department/version constraints in Chroma similarity search, then `metadata_matches()` | Finds passages by embedding similarity rather than exact wording |
| BM25 | `tokens()` uses lowercase `[a-z0-9]+`; `corpus()` caches all stored documents; `bm25_retrieve()` filters authorized documents, builds BM25 over that subset, sorts scores with stable index tie-breaking | Rewards matching terms using lexical statistics |
| Hybrid | `hybrid_retrieve()` asks each retriever for eight results, then `rrf()` deduplicates and combines ranks | A passage appearing highly in both lists receives more credit |
| Optional reranker | `reranker.py::rerank()` scores question/passage pairs with `cross-encoder/ms-marco-MiniLM-L-6-v2` | More expensive joint relevance scoring; not wired into current Q&A/evaluator strategies |

RRF uses `score(chunk) = sum(1 / (60 + rank))`, starting ranks at 1. Ties are sorted by chunk ID. It combines **ranks**, not raw dense/BM25 scores. Missing chunk IDs raise `ValueError` rather than silently inventing an identity.

Important limits: hybrid branches run sequentially; each has fixed eight candidates even when the caller asks for 20. Their union is at most 16 chunks before deduplication. BM25 returns top entries even when scores carry little relevance; no relevance threshold is applied. Dense effective-date filtering happens after top-k selection, so qualifying later candidates are not backfilled. The top-level `source_types` argument on retrieval helpers is not applied independently; current callers put it into `filters`.

## Knowledge request lifecycle

```mermaid
sequenceDiagram
    participant U as Streamlit
    participant A as FastAPI
    participant M as Memory
    participant R as Retrieval
    participant G as Gemini
    U->>A: POST /knowledge/session with API key
    A-->>U: session_id
    U->>A: POST /knowledge/query?session_id=...
    A->>A: Authenticate and verify session ownership
    A->>M: Read user/session history
    opt Existing history
        A->>G: Rewrite follow-up using last six messages
        G-->>A: Standalone retrieval query, or fallback
    end
    A->>R: Hybrid search with trusted role filters
    R-->>A: Candidate documents
    A->>A: Recheck document metadata
    alt No authorized evidence
        A->>M: Save abstention turn
    else Evidence available
        A->>G: Context plus original question
        G-->>A: Answer or provider error
        A->>A: Validate citation IDs / return unavailable fallback
        A->>M: Save completed turn
    end
    A-->>U: Answer, citations, excerpts, flags, rewritten query
```

`generation/service.py::answer_question()` validates a nonblank question, available strategy, source types, top_k 1–20, trusted role and nonempty user/session IDs. The API additionally validates session ownership; calling this function directly is not equivalent to authenticated HTTP access.

The grounded prompt distinguishes policies, procedures and historical cases; prohibits inventing individual claim facts from generic documents; requests exact chunk IDs; and requests `INSUFFICIENT_EVIDENCE` when meaningful support is absent.

### Citation behavior

`CITATION_RE` extracts chunk-ID-shaped text (not strictly only square-bracketed citations). The service requires at least one recognized retrieved ID, rejects answers containing any recognized unknown ID, and abstains on the sentinel. It returns citation document/page/source details and retrieved chunks.

This is referential validation, not entailment checking. A model can cite a real passage for an unsupported statement. The regex also cannot recognize every malformed citation format. Assessment report `citations` lists all retrieved evidence IDs, which is different from answer-specific citations.

If answer generation fails after retrieval, the response sets `abstained: true` and `generation_unavailable: true` and provides authorized sources for manual review. Those citation objects indicate available evidence, not a successfully generated explanation. Retrieval exceptions occur outside this generation fallback.

## Conversation memory: four different kinds of state

| State | Implementation | Lifetime |
|---|---|---|
| UI conversation and cached views | Streamlit `st.session_state` | Browser-session/application behavior; not durable business storage |
| API session owner registry | `api/app.py::SESSIONS` plus `SESSION_LOCK` | Backend process memory |
| Conversation messages | `conversation/memory.py::_sessions[(user_id, session_id)]` | Backend process memory; no TTL or size cap |
| Assessment/review workflow | LangGraph SQLite savers | Durable local checkpoints, independent of chat |

`get_history()` returns copied message dictionaries; `add_message()` restricts roles to user/assistant. `contextualize_query()` sends the last six messages to the model and falls back to the original question on failure or empty output. Full stored history is not bounded to six messages—only the rewrite context is.

**Subtle limitation:** the rewritten question is used for retrieval, but answer generation still receives the original question without chat history. This can help retrieval while leaving an ambiguous follow-up for generation. No independent rewrite-quality evaluation is implemented.

Sources: [generation service](../../src/knowledgehub/generation/service.py), [retrieval](../../src/knowledgehub/retrieval/hybrid.py), [memory](../../src/knowledgehub/conversation/memory.py), [contextualizer](../../src/knowledgehub/conversation/contextualizer.py).
