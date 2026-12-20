# KnowledgeHub

KnowledgeHub is an incremental AI-powered motor insurance
knowledge and claims-assistance application developed for
Northstar Assurance.

The project progresses from Day 32 to Day 40, with each
increment extending the same codebase.

## Technology Stack

- Python
- LangChain
- Google Gemini
- ChromaDB
- FastAPI
- Pytest
- Jupyter Notebooks
- LangGraph
- Streamlit
- SQLite (local checkpoints and review audit)

## Implementation Progress

### Day 32: Document Ingestion and ChromaDB ✅

Implemented a metadata-driven ingestion pipeline for
insurance policies, SOPs, and historical claim summaries.

Key accomplishments:
- Indexed 19 documents into 38 chunks.
- Implemented Gemini embeddings and persistent ChromaDB.
- Preserved document metadata and provenance.
- Verified idempotent ingestion and document reindexing.
- Passed 17 automated tests.

[Detailed Day 32 Documentation](docs/day32.md)

### Day 33: Grounded RAG and Hybrid Retrieval ⚠️

Extended KnowledgeHub with grounded question answering
and multiple retrieval strategies.

Key accomplishments:
- Implemented dense retrieval, BM25, and hybrid RRF.
- Integrated Gemini for grounded answer generation.
- Implemented citations and abstention handling.
- Evaluated retrieval using 20 golden questions.
- Added faithfulness evaluation using Gemini as a judge.
- Implemented a FastAPI query endpoint.

Best recorded results:
- Recall@5: 97.22% (Dense)
- MRR: 91.67% (Hybrid RRF)
- Citation-ID validity: 100%

Pending:
- Cross-encoder model download.
- Four-strategy evaluation.

## Day 34: Enterprise Filters and Conversational Retrieval

Extended KnowledgeHub with role-aware document retrieval, secure session-based conversations, query contextualisation, and API-key-protected development identities. Claims officers can access `shared` and `claims_officer` material; claims reviewers can additionally access `claims_reviewer` material. Unknown roles are denied. The three-turn motor-policy/theft/expiry demonstration ran successfully, and the Day 34 automated acceptance suite passed **9 tests**. A lightweight knowledge graph was intentionally not implemented. See `DAY34_README.md` for details.


## Day 35: Gemini Function Calling

### Objective

Enable KnowledgeHub to retrieve authoritative synthetic
claim information and apply deterministic coverage and
repair-estimation rules through Gemini function calling.

### Implemented Tools

1. get_claim_details
   - Retrieves claim records.
   - Returns CLAIM_NOT_FOUND for unknown claims.

2. lookup_policy_coverage
   - Evaluates policy dates and coverage conditions.
   - Applies deterministic Python rules.
   - Returns preliminary coverage assessments.

3. calculate_repair_estimate
   - Uses the synthetic repair rate card.
   - Calculates parts, labour, severity adjustments,
     tax and indicative totals.

### Architecture

User question
    -> Gemini tool selection
    -> Pydantic argument validation
    -> Python tool execution
    -> Structured tool result
    -> Gemini explanation

### Data Sources

- data/structured_data/claims.json
- data/structured_data/policies.json
- data/structured_data/coverage_rules.json
- data/structured_data/rate_card.json

### Testing

Run:

python -m pytest tests/unit/test_day35_tools.py -v

python -m pytest tests/unit/test_day35_agent.py -v

### Demo

notebooks/day35_demo.ipynb

### Limitations

- Synthetic insurance data only.
- Coverage assessments are preliminary.
- Repair estimates are indicative.
- No final settlement or claim approval.
- Single-claim orchestration.
- Model-driven tool selection requires acceptance testing.

## Day 36 | LangGraph preliminary claims assessment ✅

Day 36 converts the Day 35 deterministic claims tools into a bounded, inspectable **LangGraph** preliminary-assessment workflow. It reuses role-filtered retrieval from Days 33–34 and preserves existing knowledge API and authentication behavior.

**Workflow:** `load_claim` → `check_policy` → `retrieve_evidence` → `calculate_estimate` → `route_assessment` → `prepare_assessment`. Unknown claims exit immediately after `load_claim`.

**Routing:** inactive policy → `needs_review`; missing mandatory information/evidence → `needs_information`; otherwise → `ready_for_human_review`. These are workflow recommendations, **not claim approvals or settlement decisions**.

**Integration:** `src/knowledgehub/workflows/claim_assessment.py`; `POST /claims/{claim_id}/preliminary-assessment` in `src/knowledgehub/api/app.py`; SQLite checkpoints at `data/checkpoints/day36.sqlite` relative to the project root; node-level duration/status traces. The demo is `notebooks/day36_demo.ipynb`.

**Validation:** 55 unit tests passed (50 prior + 5 Day 36). Live checks passed for CLM-1004, inactive-policy CLM-1005/CLM-1007, unknown CLM-9999, isolated missing-evidence routing, FastAPI response, checkpoint retrieval across processes, and the full demonstration notebook. CLM-1004 returned `ready_for_human_review`, coverage `needs_review`, eight citation IDs and an indicative ₹29,500 estimate.

**Known limitations:** Evidence presence does not establish claim-specific relevance; missing-evidence routing was tested directly, not as a full retrieval-failure integration case. SQLite and development API keys are local-demo infrastructure, not production deployment. The six-node trace is available, but trace persistence and authorization for later retrieval should be hardened before production use.



### Day 37 | Prompt-specialized agents, human review and Streamlit ✅ (MVP)

Day 37 extends the Day 36 preliminary assessment with two Gemini-powered specialists using **one Gemini model and separate role prompts**. The Policy Specialist interprets role-authorized policy excerpts; the Evidence Specialist interprets SOP excerpts and reports missing evidence. Both return Pydantic-validated findings with retrieved chunk citations. A LangGraph supervisor invokes them and merges findings with deterministic coverage and repair-estimation outputs, which remain authoritative. The model cannot settle or approve a claim.

The workflow adds human review via LangGraph `interrupt()` / `Command(resume=...)`, SQLite checkpoints and durable review/audit records. An authenticated claims officer submits an existing claim; a distinct claims reviewer can **approve for progression**, **override with a reason**, or **request more information**. A read-only pending-review queue and grouped audit timeline are available in Streamlit. The interface also offers policy/SOP knowledge Q&A, read-only refresh of the **10 seeded claims**, and structured preliminary assessments. **Claim creation was intentionally removed** to remain in scope.

**API:** `GET /claims`, `POST /claims/{claim_id}/preliminary-assessment`, `POST /claims/{claim_id}/submit-for-review`, `GET /reviews?status=pending_review`, `POST /reviews/{review_id}/decision`, `GET /cases/{case_id}/audit`; the existing knowledge session/query endpoints remain.

**Implementation:** `src/knowledgehub/workflows/{claim_assessment,specialists,review}.py`, `src/knowledgehub/api/app.py`, `src/knowledgehub/claims/tools.py`, and the Streamlit app. Conversation sessions, assessment execution threads, review threads and persistent case audit are distinct.

**Validation:** User reported **66 passing unit tests** after the Gemini specialist upgrade, plus a live Gemini-generated specialist response. Earlier live FastAPI checks confirmed request-more-information and audit transitions. This is a Day 37 **MVP**, not a production-ready insurance adjudication service.

**Limitations:** Gemini invocation has a deterministic fallback; unit-test success alone does not prove an LLM call. The request-more-information branch records missing items but does not implement evidence upload/reopening. Concurrency, robust identity/session management, audit authorization and production persistence require hardening. See `docs/day37/README.md`.


### Day 38 | MCP (intentionally skipped)

Day 38 was excluded following trainer guidance. No MCP integration was implemented.

### Day 39 | Reliability hardening ✅ (reduced MVP scope)

Day 39 adds bounded retries and failure-aware Gemini fallbacks without changing the established claims workflow, human-review process, or Streamlit interface.

**Implemented:**
- `src/knowledgehub/reliability.py`: shared transient-error classification and retry helper. At most **2 retries** after the initial attempt (**3 total attempts**), with short bounded exponential backoff and jitter.
- `src/knowledgehub/generation/service.py`: retries generation calls on transient errors and returns a clear generation-unavailable response with authorized retrieved citation details if generation fails. The response marks `abstained: true` and `generation_unavailable: true` rather than claiming an answer was generated.
- `src/knowledgehub/workflows/specialists.py`: Gemini specialist invocation configured with a **20-second timeout** and internal model retries disabled; the shared helper handles transient retries. Existing deterministic specialist fallbacks remain, with an explanatory note when generation is unavailable or skipped.
- `tests/unit/test_day39_reliability.py`: timeout-then-success, exhausted retries, invalid input (no retry), and permission error classification.

**Validation:** **70 tests passing**, as reported by the developer (66 prior tests plus 4 Day 39 reliability tests). The new retry unit tests also passed in isolation. Live Gemini timeout behavior and end-to-end fallback were not independently verified.

**Explicitly excluded:** streaming endpoint/UI, Google ADK proof of concept/comparison, MCP timeouts, review-request idempotency keys, and embedding/database timeout hardening. These are not completed Day 39 acceptance criteria.

**Limitations:** The timeout supplied on knowledge-generation invocation requires verification against the installed Gemini/LangChain integration. Specialist fallback may occur for reasons beyond provider unavailability. Retry classification covers known transient exception types/statuses but not every provider-specific exception. No production reliability guarantee is claimed.

See [`docs/day39/README.md`](docs/day39/README.md) for scope, code locations, test commands and remaining gaps.
