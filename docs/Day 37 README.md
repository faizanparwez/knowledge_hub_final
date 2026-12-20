# Day 37 | Specialist agents, human review and memory boundaries

**Status:** MVP complete. **Latest user-reported regression suite:** 66 passed after the Gemini upgrade.

## Scope
- Operates on the existing **10 synthetic claims** in `data/structured_data/claims.json`; no new-claim registration or custom claim database.
- The UI is **Streamlit**, backed by authenticated **FastAPI** endpoints.
- Outputs are preliminary recommendations, not settlement or automatic claim approvals.

## Workflow
1. Officer selects a seeded claim and runs preliminary assessment.
2. LangGraph loads the claim, checks policy via deterministic Python rules, retrieves role-filtered policy/SOP evidence and calculates indicative repair estimate.
3. `retrieve_evidence` passes authorized excerpt text plus chunk IDs to `supervise_specialists`.
4. **Policy Specialist:** Gemini with a policy-specific prompt and `PolicyFindings` Pydantic output (clauses, exclusions, conflicts, citations).
5. **Evidence Specialist:** the same Gemini model with an evidence-specific prompt and `EvidenceFindings` output (required/present/missing evidence, citations).
6. Supervisor/coordinator merges findings and authoritative tool results into the preliminary report. Citation IDs are restricted to retrieved chunks; LLM failures fall back to bounded deterministic findings.
7. Officer submits for review. A separate LangGraph review thread pauses at `interrupt()` and is checkpointed in SQLite.
8. Reviewer uses `Command(resume=...)` for `approve` (progression only), `override` (reason and replacement recommendation), or `request_more_information` (missing items required).
9. Review status, reviewer identity, original recommendation, timestamps and audit transitions persist separately from chat memory.

## Important files
- `src/knowledgehub/workflows/claim_assessment.py`: assessment state, graph, retrieval and report.
- `src/knowledgehub/workflows/specialists.py`: two prompt-specialized Gemini agents, Pydantic schemas, supervisor/coordinator.
- `src/knowledgehub/workflows/review.py`: interrupt/resume, decision validation, SQLite review and audit.
- `src/knowledgehub/claims/tools.py`: reads the original structured claims.
- `src/knowledgehub/api/app.py`: authenticated APIs.
- `streamlit_app.py`: UI (actual location may vary in local project).

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/claims` | Read-only list of seeded claims |
| POST | `/claims/{claim_id}/preliminary-assessment` | Preliminary assessment |
| POST | `/claims/{claim_id}/submit-for-review` | Start human review |
| GET | `/reviews?status=pending_review` | Reviewer queue |
| POST | `/reviews/{review_id}/decision` | Reviewer decision |
| GET | `/cases/{case_id}/audit` | Case audit history |
| POST | `/knowledge/session` | New conversation session |
| POST | `/knowledge/query` | Grounded knowledge Q&A |

## Memory and security boundaries
- Knowledge conversation: authenticated `(user_id, session_id)`.
- Assessment: fresh execution/thread ID per run, with LangGraph SQLite checkpointing.
- Human review: distinct `review_id` and checkpoint `thread_id`, not a chat session.
- Case/audit: claim ID ties together durable review events; audit remains independent of conversational history.
- Role-filtered retrieval is applied before LLM interpretation. Development API keys are not production identity management.

## Running and verifying
From project root in Windows PowerShell:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m pytest tests/unit/ -v
python -m uvicorn knowledgehub.api.app:app --reload
```

In another terminal, launch Streamlit from the folder containing the app:

```powershell
python -m streamlit run streamlit_app.py
```

Gemini specialists require `GOOGLE_API_KEY` and `langchain-google-genai`; `KNOWLEDGEHUB_SPECIALIST_MODEL` can override the default model. Confirm a live specialist note/response to distinguish Gemini from fallback. Do not expose API keys in screenshots or logs.

**Acceptance evidence:** 66 tests reported passing; live Gemini specialist output reported; FastAPI request-more-information and two audit events previously observed. Full three-branch live Streamlit walkthrough has not been independently confirmed.

## Known limitations
- `request_more_information` records missing items but does not implement evidence upload and reopening.
- Gemini errors can fall back to deterministic findings; tests may pass without exercising Gemini.
- Specialist prompts are distinct, but coordination is a bounded sequential supervisor, not autonomous agent negotiation or dynamic routing.
- Concurrent review submissions, persistent audit authorization and production-grade authentication need hardening.
- Synthetic claims and indicative repair costs only; never use as final claim settlement.
