# Day 34: Enterprise Filters and Conversational Retrieval

## Objective
Provide role-appropriate information and support follow-up questions without leaking conversation histories across users.

## Implemented
- **Metadata authorization:** `security/filters.py` enforces role permissions and optional source type, department, version, and effective-date filters. Missing/unknown roles fail closed.
- **Secure retrieval:** Dense retrieval uses Chroma metadata restrictions; BM25 filters its candidate corpus before ranking; hybrid combines authorized results. Generation applies an additional metadata check before sending context to Gemini.
- **Conversational retrieval:** `conversation/memory.py` stores in-process messages by `(user_id, session_id)`; `conversation/contextualizer.py` rewrites follow-ups into standalone retrieval queries. The grounded answer prompt still receives the original question.
- **Grounded generation:** Citation validation and abstention behavior retained from Day 33; responses include `applied_filters` and `rewritten_query`.
- **API demo authentication:** Two server-configured test identities (`officer_001`, `reviewer_001`) use `X-API-Key`. Sessions are server-created, bound to the user and role, and cross-user requests are denied.

## Verified outcomes
- Chroma collection: **38 chunks**; **25 shared** and **13 claims_reviewer**.
- Reviewer-only historical claim chunks (HIST-001 to HIST-008) were accessible to a reviewer but not a claims officer.
- Missing/unknown role denied.
- Three-turn sequence completed with grounded answers and citations:
  1. What is covered under the comprehensive motor policy?
  2. What about theft?
  3. Does that still apply if the policy expired before the incident?
- Session memory isolation was checked.
- **9 automated acceptance tests passed** in the user's environment; the demo notebook also ran successfully.

## Demo
From the project root, run:

```powershell
$env:PYTHONPATH="src"
python -m pytest -v tests/test_day34_acceptance.py
uvicorn knowledgehub.api.app:app --reload --app-dir src
```

Open `notebooks/day34_demo.ipynb` in the project environment for the interactive demonstration. In FastAPI Swagger (`/docs`), authorize with the server-configured development API key, create a session with `POST /knowledge/session`, then submit follow-up questions to `POST /knowledge/query` using that session ID.

## Configuration
Set `OFFICER_API_KEY` and `REVIEWER_API_KEY` in your local `.env`; do not commit secrets. The API must load `.env` before creating its user configuration.

## Limitations and deferred scope
- The **knowledge relationship graph and graph-assisted query expansion** from the original Day 34 specification were intentionally skipped; their acceptance criteria are **not** satisfied.
- Authentication uses local development API keys, not production identity verification.
- Session ownership and conversation history are in memory and not durable across restarts or shared across workers.
- The conversational rewrite demonstration was manually verified; the nine-test suite does not independently score rewrite quality.
- The unused Hugging Face reranking path remains excluded due to earlier connectivity issues.

## Key files
- `src/knowledgehub/security/filters.py`
- `src/knowledgehub/retrieval/{dense,bm25,hybrid}.py`
- `src/knowledgehub/conversation/{memory,contextualizer}.py`
- `src/knowledgehub/generation/{model,service}.py`
- `src/knowledgehub/api/app.py`
- `notebooks/day34_demo.ipynb`
- `tests/test_day34_acceptance.py`
