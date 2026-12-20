# KnowledgeHub | Day 33: Grounded RAG and Retrieval Evaluation

**Project:** Northstar Assurance motor-insurance KnowledgeHub  
**Status:** Partially complete. Three retrieval configurations evaluated; cross-encoder execution and four-way comparison pending.  
**Prerequisite:** Day 32 persistent Chroma collection (`knowledgehub_claims`, 38 chunks from 19 PDFs).

## Objective
Answer motor insurance policy and SOP questions from retrieved evidence, with traceable citations and safe abstention. Historical case outcomes must not be presented as policy rules or used to determine coverage for a new claim.

## Implemented
- Dense retrieval over existing ChromaDB; baseline uses up to 8 chunks.
- BM25 lexical retrieval over the same stored chunk corpus.
- Hybrid reciprocal rank fusion (RRF, `k=60`), deduplicated by `chunk_id`.
- Grounded Gemini answer generation (`gemini-3.5-flash-lite` in local testing), citation extraction/validation against supplied chunk IDs, and abstention.
- Source-type filtering and FastAPI `POST /knowledge/query`; `session_id` accepted but conversational memory is deferred to Day 34.
- Trainer-provided 20-question golden dataset: `data/evaluation/rag_golden_questions.json` (18 answerable, 2 unanswerable).
- Retrieval evaluation: document-ID Recall@5 and MRR. Answer evaluation: citation-ID validity, abstention accuracy, and binary Gemini-as-judge faithfulness (abstentions excluded).
- Four Day 33 unit tests passed; dense/BM25/hybrid retrieval and grounded answers exercised locally.

## Recorded evaluation results
Results reported from the most recent local `--generate` evaluation run (20 questions; retrieval metrics on the 18 answerable questions). Scores can vary across runs because generation and LLM judging are nondeterministic.

| Metric | Dense | BM25 | Hybrid RRF |
|---|---:|---:|---:|
| Recall@5 (document-level) | 97.22% | 88.89% | 91.67% |
| MRR | 86.57% | 84.44% | 91.67% |
| Citation-ID validity | 100% | 100% | 100% |
| Abstention accuracy | 90% | 100% | 95% |
| Faithfulness (Gemini PASS rate on answered questions) | 84.21% | 66.67% | 83.33% |

**Interpretation:** Dense had highest recall and judge faithfulness; hybrid RRF had highest MRR; BM25 had highest abstention accuracy in this run. Citation-ID validity only confirms references belong to chunks passed to Gemini, not that every claim is supported. Faithfulness is a preliminary LLM-judge estimate, not a verified human score.

## Current limitations and pending acceptance criteria
1. **Cross-encoder reranker:** `cross-encoder/ms-marco-MiniLM-L-6-v2` failed to download from Hugging Face (missing `X-Repo-Commit` header, likely network/proxy interference). `retrieval/reranker.py` exists but has not executed successfully. The required hybrid+cross-encoder fourth configuration and four-way evaluation are pending. Do not label a Gemini or hybrid fallback as a cross-encoder result.
2. **Historical vs policy retrieval:** Golden question Q12 about whether old claim outcomes determine new coverage retrieved historical examples but missed expected policy `POL-001`; the system abstained. Avoid hardcoding golden source IDs into production retrieval.
3. **Citation support:** The code checks cited chunk IDs against the provided context; stronger claim-to-passage support verification is still desirable.
4. **API:** Tests were exercised manually in Swagger; automated endpoint integration tests and final demo evidence remain to be saved. Invalid source-type filters should return validation errors rather than silently yielding empty retrieval.
5. **Evaluation:** Results above predate any future model, prompt, or retrieval changes. Re-run after such changes; do not treat them as post-fix scores.

## Key paths
- `src/knowledgehub/retrieval/{dense,bm25,hybrid,reranker}.py`
- `src/knowledgehub/generation/{prompts,service}.py`
- `src/knowledgehub/evaluation/{evaluate,faithfulness}.py`
- `src/knowledgehub/api/app.py`
- `data/evaluation/rag_golden_questions.json` (trainer-provided; preserve)
- `data/evaluation/day33_report.json` (generated locally)
- `notebooks/day33_demo_clean.ipynb` (clean demonstration notebook)

## Setup and run (PowerShell, from project root)
```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="src"
pip install -r requirements-day33.txt
pytest tests/unit/test_day33.py -q
python -m knowledgehub.evaluation.evaluate --generate
uvicorn knowledgehub.api.app:app --reload
```

Gemini credentials must be available through the existing `.env` (`GOOGLE_API_KEY` or `GEMINI_API_KEY`), loaded by the application. The evaluation command makes multiple paid/quota-limited Gemini calls; use the saved report for demos instead of rerunning it unnecessarily. The current API may need `strategy="hybrid"` in `api/app.py` until cross-encoder model access is resolved.

Swagger UI: `http://127.0.0.1:8000/docs`.

Example request:
```json
{"question":"Does third-party-only cover damage to the policyholder's own vehicle?","source_types":["policy"],"top_k":8,"session_id":null}
```

Use `source_types: null` to search all types. Never send Swagger's placeholder `["string"]` as a filter. Verify actual stored source-type values before filtering.

## Demo checklist
1. Run `notebooks/day33_demo_clean.ipynb` from the repository's `notebooks/` folder (or project root).
2. Show one policy answer, one SOP answer, and one deliberately unanswerable question.
3. Show retrieved rankings, chunk IDs, document IDs, pages, and abstention flags.
4. Display the saved evaluation comparison; explain that the fourth strategy is pending.
5. Save the executed notebook with outputs. Keep the exploratory notebook separately.

## Handoff
Day 33 is **not fully accepted** until the cross-encoder runs and the required four-strategy evaluation and final demo are completed. Day 32 ingestion and persisted Chroma data remain unchanged.
