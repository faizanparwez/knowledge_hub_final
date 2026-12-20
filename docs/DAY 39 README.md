# Day 39 | Reliability hardening (reduced scope)

## Objective

Improve KnowledgeHub resilience when Gemini calls fail, while preserving grounded citations and avoiding false successful-generation responses. This is a deliberately reduced Day 39 implementation; streaming and Google ADK were excluded.

## Implemented

| Area | Implementation |
| --- | --- |
| Retry policy | `src/knowledgehub/reliability.py`: initial attempt + at most 2 retries, short bounded exponential backoff and jitter. |
| Transient failures | Timeouts, connection failures, selected Google API temporary errors, and HTTP 408/429/500/502/503/504. |
| Non-retryable failures | Unknown errors, validation errors, permission failures, not-found and deterministic business outcomes are not intentionally retried. |
| Knowledge answer fallback | `src/knowledgehub/generation/service.py`: on generation failure, return a generation-unavailable message, retrieved authorized citations, `abstained: true`, and `generation_unavailable: true`. |
| Specialist fallback | `src/knowledgehub/workflows/specialists.py`: Gemini configured with a 20-second timeout and disabled SDK retries; bounded helper retries; deterministic findings retained with an explanatory note. |
| Tests | `tests/unit/test_day39_reliability.py`: 4 retry/classification tests. |

## Files changed

- New: `src/knowledgehub/reliability.py`
- Updated: `src/knowledgehub/generation/service.py`
- Updated: `src/knowledgehub/workflows/specialists.py`
- New: `tests/unit/test_day39_reliability.py`

The Day 37 LangGraph assessment, review workflow, API routes and Streamlit UI were not intentionally modified for Day 39.

## Testing

From the project root in PowerShell:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m pytest tests/unit/test_day39_reliability.py -v
python -m pytest tests/unit/ -v
```

**Reported result: 70 passing tests** (previous baseline 66 plus 4 new tests). These confirm the local test suite, not a production deployment. The retry tests were also executed successfully in an isolated environment.

## What happens on failure?

1. A Gemini operation is attempted.
2. If it raises a recognized transient error, it can be retried twice with bounded delay.
3. A non-transient error exits the retry helper immediately.
4. If knowledge-answer generation still fails, the user receives an explicit unavailable response with authorized retrieved citation metadata, not a fabricated answer.
5. If a specialist invocation fails or is skipped, the existing deterministic specialist findings remain available. Neither the model nor its fallback makes final claim-approval decisions.

## Intentionally excluded

- Streaming progress events, endpoint and UI.
- Google ADK proof of concept and LangGraph/ADK comparison.
- MCP calls and timeouts (Day 38 was skipped).
- Review-request idempotency keys.
- Embedding and database timeout/retry hardening.

These are **unmet parts of the original Day 39 trainer specification**, not implemented features.

## Known limitations

- Knowledge-generation `timeout` invocation argument needs live verification with the installed `langchain-google-genai` version; do not treat it as a verified hard deadline.
- Retry coverage is based on selected exception classes/status codes, not all possible Gemini provider failures.
- Specialist fallback does not distinguish all failure causes (for example, missing API key or no usable passages).
- The 70 passing tests do not prove a live Gemini outage/recovery scenario or a full citation-preserving fallback integration test.
- No changes were made to review-request creation, so existing active-review duplicate guards remain but do not provide true idempotency-key semantics.

## Status

**Day 39 reduced reliability scope: MVP implemented and unit-tested.** Full Day 39 acceptance is not claimed.
