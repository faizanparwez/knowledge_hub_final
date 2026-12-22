# 06. API contracts and frontend

## API entry point and authentication

`src/knowledgehub/api/app.py` defines `FastAPI(title="Northstar Assurance KnowledgeHub", version="1.1.0")`. `load_dotenv()` runs before dependent services are imported. `get_current_user()` reads `X-API-Key`, compares it with configured static identities and returns trusted `user_id`/`role`. Requests never select their own role.

There are 12 explicit application routes. Framework-generated OpenAPI/docs routes are additional documentation interfaces, not custom business endpoints. No response models are declared; most responses are dictionaries.

## Endpoint reference

“Both” means either configured officer or reviewer identity.

| Method and path | Access | Input | Success result / important failures |
|---|---|---|---|
| `GET /health` | Public | None | `status`, version, key-presence booleans, counts, configured model names, vector-store status; not a live Gemini probe |
| `GET /me` | Both | Header | `{user_id, role}` |
| `POST /knowledge/session` | Both | No body required | `{session_id}` stored with identity ownership |
| `POST /knowledge/query` | Both | Required query parameter `session_id`; JSON `QueryRequest` | answer/citations/chunks/abstention/filters/rewrite; unauthorized session 403, service ValueError 400 |
| `GET /claims` | Both | None | `{claims: [...]}` enriched with policy type/status, IDV and deductible |
| `GET /claims/{claim_id}` | Both | Valid formatted ID | `{claim, policy}`; 422 invalid format, 404 absent claim; nested claim includes `ok` |
| `GET /policies` | Both | None | `{policies: [...]}` |
| `POST /claims/{claim_id}/preliminary-assessment` | Both | ID; no body | Report plus `trace`/`execution_id`, or error dictionary; unknown well-formed ID can return HTTP 200 with `status: error` |
| `POST /claims/{claim_id}/submit-for-review` | Officer | Optional JSON `{execution_id}` | `review_id`, claim, status, original recommendation, report; 400 active-review/assessment error, 403 wrong role |
| `GET /reviews` | Reviewer | `status` query, default `pending_review` | `{reviews: [...]}`, capped at 100; accepts pending, approved, overridden, awaiting-information or `all`; invalid enum 422 |
| `POST /reviews/{review_id}/decision` | Reviewer | `Decision` body | review/claim/status/original and final recommendation/decision/missing items; 404 absent, 409 already decided or not paused, 403 wrong role/self-review, 422 invalid body |
| `GET /cases/{case_id}/audit` | Both | Valid claim-format ID | `{case_id, events}`; no claim-existence check, so unknown formatted ID can return an empty list |

Missing/invalid API keys produce 401 on authenticated endpoints. Uncaught service/database/retrieval exceptions are not uniformly mapped into structured errors; they may surface as server errors.

`QueryRequest`: `question` minimum length 1; optional `source_types` list of `policy`, `sop`, `historical_claim`; optional `top_k` 1–20; optional `department`, `version`, `effective_date`. Whitespace-only questions pass minimum length but fail the service's nonblank check. API routes force `strategy="hybrid"`; clients cannot select dense/BM25 through this endpoint.

## Request and response examples

Examples show payload shapes; generated language, source ranking and UUIDs are not fixed outputs. Supply credentials from your own environment; no literal keys are needed in documentation.

```http
POST /knowledge/query?session_id=<returned-session-id>
Content-Type: application/json
X-API-Key: <configured-role-key>

{"question":"What documents are required when registering a new motor claim?","source_types":["sop"],"top_k":5}
```

Normal response fields are `answer`, `citations` (chunk/document/page/source type), `retrieved_chunks` (text and metadata), `abstained`, `applied_filters`, `rewritten_query`. Generation failure adds `generation_unavailable: true`; this field need not appear on successful responses.

```json
{"execution_id":"<execution-id-from-the-officers-assessment>"}
```

Use that body for submission. It is a lookup hint to the server cache, not a client-authored report or checkpoint ID. Cache miss triggers reassessment, not automatic rejection.

```json
{"decision":"override","new_recommendation":"needs_review","reason":"Additional manual verification required."}
```

```json
{"decision":"request_more_information","missing_items":["close_up_damage_photos"]}
```

## Streamlit architecture

`src/knowledgehub/streamlit_app.py` is one Python module with reusable render/client functions and page branches, not a React application or client-side router. Streamlit reruns the script on interactions. `.streamlit/config.toml` defines the navy/slate theme and headless mode; inline CSS styles cards/badges. `esc()` wraps HTML escaping for dynamic HTML rendering.

| Screen | Behavior and source |
|---|---|
| Claims Dashboard | `ensure_claims()` caches enriched records; local search, status/damage/policy filters, aggregate fixture counts/value, inspector and navigation |
| Preliminary Assessment | Officer navigation; run graph, keep selected-claim report, submit with execution ID; `assessment_view()` shows policy context, costs, variance, evidence, specialists, trace and raw JSON |
| Knowledge Assistant | Creates API session, offers prompts/source filters/top_k, sends chat query, displays citations/excerpts/rewritten query and failure flags |
| Human Review | Reviewer navigation; status-filtered cached queue, stored report, decision input, cache invalidation after recording |
| Audit Timeline | Fetches claim events, groups by review ID and renders transitions |

`api()` uses `requests.request`, a 120-second timeout, JSON bodies/query params and the selected role's server-side key. It shows HTTP errors, catches `RequestException`, and returns `None` on failures. Requests execute synchronously while spinners display. No SSE, WebSocket or token streaming is present.

### State and identity behavior

`st.session_state` holds `session_id`, `chat`, `claims`, `assessment`, selected claim/navigation, review/audit/health caches and refresh markers. `(role, key)` is the identity marker; switching it clears the listed identity-scoped caches. Changing selected claim invalidates the previous assessment. `navigate_to()` updates state and calls `st.rerun()`.

The editable API base URL is **not** part of the identity marker, so changing the backend can leave sessions/caches associated with another backend. Cached health/claims/reviews can be stale until refresh. New chat session does not delete old backend memory.

The UI limits assessment actions to officers, while the API allows both roles to run assessments. The UI's role picker is a **demo persona switch**, not a login boundary: a user who can access this UI can select either configured identity. Backend authorization still matters for direct API callers, but this UI must not be presented as production user separation.

Sources: [API](../../src/knowledgehub/api/app.py), [Streamlit](../../src/knowledgehub/streamlit_app.py), [theme](../../.streamlit/config.toml).
