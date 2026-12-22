# 09. Testing, golden datasets and verification

## Test organization

`pyproject.toml` sets `pythonpath = ["src"]` and default `testpaths = ["tests/unit"]`. Run from the project root because PDF/metadata tests use relative data paths. Tests mix `src.knowledgehub` and `knowledgehub` imports; standardizing the namespace is a future cleanup.

| Test module | What it checks | Boundary |
|---|---|---|
| `test_metadata.py` | 19 records, required fields, null optional date | Metadata strings, not all business schema constraints |
| `test_loaders.py` | PDF corpus, provenance, missing-file reporting | Uses local PDFs |
| `test_chunking.py` | Normalization copies, nonempty chunks, metadata, size comparison | Does not evaluate retrieval answer quality |
| `test_day33.py` | RRF deduplication, page labels, context formatting, metrics | No full generated-answer validation test |
| `test_day34.py` | Access matrix, invalid roles, filters, memory/session ownership | Contains a live retrieval test despite being under unit tests |
| `test_day35_tools.py` | Claim/policy validation, date exclusion, deterministic 29,500 total | Duplicate function name `test_invalid_incident_date` means only its later definition is collected |
| `test_day35_agent.py` | Tool adapter errors, text normalization, lookup-before-coverage guard | Uses mocks for model sequence; does not prove live model tool selection |
| `test_day36.py` | Unknown-claim early exit, initial routing, claim preservation | Does not prove final supervisor priority from every initial state |
| `test_day37.py` | Specialist result preservation, three real graph pause/resume branches, validation, audit | Temporary SQLite and mocked assessment; no full remote-model workflow |
| `test_day37_boundaries.py` | API role checks and audit persistence on reopened connection | Some endpoint checks invoke Python directly rather than full HTTP |
| `test_day39_reliability.py` | Timeout recovery, retry exhaustion, nonretryable error | Injected exceptions, no live provider outage |
| `test_phase1_fixes.py` | Policy context, theft/fire basis, fallback reason, variance/system gaps, cached report reuse, API contracts | Includes local health/Chroma inspection |
| `tests/integration/test_indexer.py` | Persisted 38 chunks, report counts, retrieval metadata and reindex | Requires live embeddings/index; reindex mutates local vector store |

`monkeypatch` replaces collaborators or environment values temporarily. `tmp_path` gives each test a temporary filesystem location. A fake model lets a test deliberately issue an invalid tool sequence, so the guard can be checked independently of whether a real model makes that mistake. Review tests exercise an actual SQLite saver and LangGraph interrupt, while substituting the expensive assessment.

## Commands and interpretation

```powershell
# Existing full unit-directory selection (includes one live retrieval test)
python -m pytest tests/unit -v

# Exclude that live retrieval case; still includes local API/Chroma checks
python -m pytest tests/unit -v -k "not restricted_retrieval_live"

# Focused deterministic retry checks
python -m pytest tests/unit/test_day39_reliability.py -v

# Explicit integration suite, after ingestion; includes a reindex write
python -m pytest tests/integration -v
```

Importing `review.py` creates its configured database, even before tests monkeypatch its connection. Set `KNOWLEDGEHUB_REVIEW_DB` and `KNOWLEDGEHUB_CHECKPOINT_DB` to disposable paths **before** starting pytest if preserving demo runtime data matters. The documentation audit used this isolation and did not run the index-mutating integration suite.

Test names and assertions provide evidence of intended coverage; only an actual completed execution establishes a pass. Historical notes report 50, 55, 66 and 70 passing tests at different development stages. They are not current independent results and should not be summed.

## Golden datasets

`data/evaluation/rag_golden_questions.json` has exactly 20 questions: 18 with expected document IDs and key facts, two marked unanswerable. Q19 asks for an unsupported electric-vehicle towing limit; Q20 asks for a named surveyor absent from the records.

`evaluation/evaluate.py::evaluate()` requires 20 cases, validates answerable annotations, builds role filters (reviewer default), and loops over dense, BM25 and hybrid. Each case retrieves five chunks. With `generate=True`, it independently invokes `answer_question()` with a fresh session ID, evaluates returned citations/abstention and judges non-abstained answers against retrieved context. It writes JSON to the selected output path.

Despite the module's “Offline” description, dense/hybrid retrieval uses provider embeddings and generation/judging require live model calls. “Offline evaluation” here means a batch evaluation separate from user requests, not a guaranteed network-free computation.

`data/evaluation/tool_test_cases.json` contains seven reference tool cases; `data/agent_scenarios/claim_workflow_scenarios.json` contains eight workflow examples. No source/test runner loads these two files automatically. Some workflow examples mention `search_knowledge`, but no such registered tool exists; actual workflow retrieval is `retrieve_evidence()` → `hybrid_retrieve()`.

## Metric definitions

| Metric | Implementation | Interpretation limit |
|---|---|---|
| Recall@5 | Unique expected document IDs found in first five chunks / expected unique document IDs | Document-level recall, not chunk precision; repeated chunks of a document occupy ranks |
| Reciprocal rank / mean RR | `1 / rank` of first relevant document within first five chunks; zero if none | Truncated at five; averaged over answerable cases |
| Citation validity | All returned citation IDs belong to returned chunks, with citation required unless abstained | Referential correctness, not factual support; abstentions count as valid |
| Abstention correctness | `response.abstained == case.unanswerable` | Generation outage on answerable case counts as incorrect abstention |
| Faithfulness | Model judge outputs exactly PASS=1, FAIL=0; others/missing values are None | Judge may be wrong; measures support against retrieved context, not completeness |

`answer_facts` must exist for answerable cases but is not used to score answer completeness/correctness. Faithfulness excludes abstentions and unparseable judge results from the mean. Retrieval and answer generation retrieve separately, so their evidence sets can differ across calls. There is no human adjudication, confidence interval, repeated-trial variability estimate or role-specific golden expected-source adaptation.

## Historical saved results

Values below are read from `data/evaluation/day33_report.json`, rounded to two decimals. They are **historical artifacts, not rerun scores for the current dependency environment**.

| Strategy | Recall@5 | MRR@5 | Citation-ID validity | Abstention correctness | Faithfulness |
|---|---:|---:|---:|---:|---:|
| Dense | 97.22% | 86.57% | 100.00% | 90.00% | 84.21% |
| BM25 | 88.89% | 84.44% | 100.00% | 100.00% | 66.67% |
| Hybrid | 91.67% | 91.67% | 100.00% | 95.00% | 83.33% |

Defensible explanation: hybrid has the highest recorded reciprocal rank, while dense has higher recorded recall and faithfulness. Do not say hybrid won every metric, citations eliminate hallucination, or these numbers describe a large production dataset. The optional cross-encoder has no fourth comparison in the report or current `STRATEGIES`.

To preserve the saved report when rerunning, use the callable's output parameter:

```python
from knowledgehub.evaluation.evaluate import evaluate
report = evaluate(
    output_path="data/evaluation/interview_rerun.json",
    generate=True,
    role="claims_reviewer",
)
```

This is a proposed live run, may incur provider usage, and was not executed for documentation.

## Documentation verification record

- Reviewed all runtime source modules, both test directories, structured data, corpus TXT mirrors/metadata, dependency/configuration files, notebook source structure, historical notes and the two available project Git commits.
- Compared API route decorators and schemas with the endpoint table; compared graph edges, final supervisor routing, review DDL and decision transitions with the diagrams and explanations.
- Checked the selected numerical example against rate-card inputs and existing assertions; distinguished original claim amount, repair total and coverage/workflow/review statuses.
- Used the local `.venv` Python 3.14.4. Observed installed versions: pytest 9.2.0, FastAPI 0.168.3, Pydantic 2.14.4, langchain-google-genai 4.6.0, LangGraph 1.3.5, checkpoint-sqlite 3.2.0, ChromaDB 1.5.9. These are observations, not a new lockfile or compatibility guarantee.
- **Fresh test result: 75 passed, 1 deselected, 2 warnings in 5.83 seconds**, using the existing unit-directory tests with `-k "not restricted_retrieval_live" -p no:cacheprovider`. This duration is a test-run measurement, not application latency. The deselected test requires live embeddings/index retrieval. The four tests in `tests/integration/test_indexer.py` were not run.
- The initial sandbox run stalled in FastAPI TestClient's Windows event-loop socket creation at `test_api_session_ownership`. A diagnostic traceback identified `socket.accept` / `_fallback_socketpair`; the rerun outside that restriction completed. This was an environment restriction observed during testing, not a demonstrated application deadlock.
- Temporary review/assessment database paths were configured before pytest. No ingestion, reset, live generation benchmark or index-mutating integration test was run. Test warnings concerned the community loader dependency and an asyncio helper deprecation; they did not fail the suite.
- Fresh local PDF extraction loaded **19 pages from 19 logical documents, zero loader failures, and 38 chunks** with the current 500/50 splitter. This checks extraction/chunk creation; it does not claim those fresh chunks were embedded or persisted.
- Compared all PDF text with TXT mirrors after whitespace normalization. Sixteen matched directly; SOP-002, SOP-003 and SOP-005 differed only in list markers (PDF extraction produced `U+007F` where the mirror uses a hyphen). The parser also emitted recoverable `startxref` warnings. Current normalization does not repair those glyphs. This is a corpus-quality limitation, not missing document content observed in the comparison.
- All 13 Markdown files passed local-link/anchor and fenced-block checks. All 12 explicit API routes were found in the endpoint table. Source Python files parsed successfully, and a narrow credential-pattern check found no credential-shaped text in the new documentation; no secret files were read for this check.
- SHA-256 comparisons of **180 pre-existing source/test/script/data/notebook/configuration files** found no changes. Project Git status showed only the new `docs/interview-preparation/` folder; tracked files remained unchanged. New Markdown whitespace was checked separately because untracked files are not included in ordinary `git diff --check`.

No live Gemini output, new retrieval benchmark, UI browser walkthrough, process-crash recovery or provider timeout guarantee is asserted by this audit.
