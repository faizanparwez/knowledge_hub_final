# 07. Security, errors, performance and scalability

## Implemented protections and their scope

| Protection | Code evidence | Limit |
|---|---|---|
| API identity from server configuration | `api/app.py::get_current_user`, `secrets.compare_digest` | Two static demo identities; no user lifecycle, expiration, rotation workflow or production login |
| Session ownership | `api/app.py::query` compares user and role with registry | Registry is in-process and has no TTL |
| Role-derived document access | `security/filters.py::ROLE_ACCESS`, `build_filters` | Metadata-based trust; no separate tenant ownership model |
| Pre-retrieval filtering | `dense_retrieve`, `bm25_retrieve` | BM25's process cache holds all documents before filtering; it is not storage isolation |
| Post-retrieval check | `answer_question`, `retrieve_evidence` | Prevents unauthorized metadata passing through these paths; cannot prove source relevance |
| Validated tool inputs | `claims/schemas.py`, `execute_tool` | Source JSON itself is loaded without a complete record-validation layer |
| Verified downstream tool arguments | `run_claims_assistant` | Model's final natural-language answer still lacks full semantic validation |
| Reviewer permissions and no self-review | API routes and `review.decide` | Both roles can read every fixture claim and audit timeline |
| Parameterized SQL | `review.py` uses placeholders | No tamper-evident/append-only enforcement for audit storage |
| Prompt boundaries | Specialist/rewrite prompts treat content as untrusted | Prompt instructions are not a complete prompt-injection defense |
| Safe trace summaries | `_trace_node` omits exception text/claim payload | Checkpoints and serialized reports still store claim/evidence content |

`allowed_access_levels()` gives officers shared/officer access; reviewers additionally receive reviewer access. Unknown roles fail closed. Current corpus uses only shared and reviewer levels. Asking for historical sources as an officer cannot expand access permissions.

The application sends authorized excerpts, conversation snippets or claim context to the configured external model provider. There is no implemented redaction pipeline, retention control or production privacy workflow. Dataset data is synthetic; do not generalize this into approval for real personal data.

## Specific security concerns from source inspection

- `streamlit_app.py` exposes both personas to UI users and permits an editable API URL while sending a configured role key. In an untrusted deployment, constrain destination configuration and replace persona switching with actual identity management. This is a source-derived credential-disclosure risk, not a tested exploit.
- `/health` is public and exposes local persistence path, model configuration names and key-presence booleans, though not key values. It is not a complete readiness check.
- No rate limiting, maximum question length, application TLS setup, explicit CORS policy or abuse budget is configured in the inspected source. A reverse proxy or hosting layer may provide controls, but none is evidenced here.
- `logger.exception` in the tool adapter can record exception detail; `logger.info` includes validated tool arguments. Safe graph tracing is not a guarantee that every log is free of sensitive data.
- `.gitignore` excludes current secrets/runtime databases. Older commit `24fc493` contained runtime database files; removing them in HEAD does not erase historical Git objects. No secret value is reproduced or claimed discovered here.
- Role filters are applied by trusted callers; low-level helpers and Python service functions are not standalone security boundaries. Keep direct internal access restricted.

## Error handling map

| Failure | Current behavior |
|---|---|
| Missing PDF or invalid record | Loader records per-file failure; ingestion can continue with other files |
| Empty normalized page | Normalizer raises; not caught per-page in ingestion driver |
| Unknown/malformed claim | Tool result vs validation exception; API behavior differs by endpoint |
| Model invents downstream arguments | Tool loop replaces them using verified claim facts |
| No authorized RAG evidence | Saved abstention response with empty citations |
| Answer-generation exception | Unavailable message plus retrieved sources and flags |
| Query rewrite exception | Original question used |
| Specialist exception/no key/no text | Bounded baseline findings plus fallback reason |
| Graph-node exception | Error code and trace; later nodes can continue/overwrite status |
| Repeat reviewer decision | Service ValueError; API 409 |
| Duplicate active review | Service ValueError; API 400, but concurrent race remains |
| Unknown stored review | API 404 |
| Client/API connectivity | Streamlit error message and `None` result |

## Retry design and observability

`reliability.py::retry_transient()` makes one initial attempt plus up to two retries. It recognizes built-in timeout/connection errors, selected Google exceptions and HTTP statuses 408, 429, 500, 502, 503, 504. Sleeps are approximately 0.5 then 1 second plus up to 0.1-second jitter. Unknown/business/permission errors are not deliberately retried.

Specialists explicitly configure 20-second timeout and `max_retries=0`, leaving retries to the helper. RAG generation and rewriting pass a timeout invocation argument to a cached model whose constructor does not disable SDK retries. Therefore three wrapper attempts do not prove at most three provider requests or a hard end-to-end deadline. The standalone tool loop and faithfulness judge do not use this wrapper; embeddings and database operations lack this retry layer.

The code offers node timings, tool execution history, standard logs, explicit fallback flags and review audit events. There are no registered LangChain callback handlers, tracing backend, correlation middleware, metrics exporter or streaming progress events. Trace duration sums exclude other request costs and must not be advertised as measured total latency.

## Performance and scaling

| Current behavior | Benefit | Limitation / proposed next step |
|---|---|---|
| Cached structured JSON and chat model | Avoid repeat load/construction | No automatic reload when files/configuration change |
| Cached BM25 corpus | Avoid repeated corpus reads | Stale after indexing; all corpus text in RAM; BM25 built anew each request |
| Dense + BM25 fixed candidate budget | Bounded merge work | Top-k expansion cannot increase candidate pool beyond two lists of eight |
| Recent assessment reuse | Avoid duplicate model work on immediate submit | Only 50 entries, process-local, no TTL or data-version fingerprint |
| Sequential specialists | Simple deterministic control flow | Adds serial provider latency; parallelization is proposed only |
| Whole-assessment lock | Protect shared checkpoint usage locally | Serializes slow model/network work across assessments |
| SQLite plus process locks | Simple local persistence | No demonstrated multi-worker correctness or high concurrency |
| Full report/excerpts in response/storage | Inspectable evidence | Larger payloads and retained context; no retention limits |
| Unbounded sessions/history | Simple conversational demo | Memory growth and restart loss; proposed TTL/shared store |

No load test, p95 latency, throughput, cost measurement or scaling benchmark was found. For production, first fix transaction/idempotency and authentication boundaries, then profile before choosing background jobs, parallel calls, shared state or different stores. These are future directions, not current achievements.
