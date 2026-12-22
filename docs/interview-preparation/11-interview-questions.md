# 11. Presenting and defending the project

## A concise opening

“Knowledge Hub is a Python demonstration workbench for synthetic motor-insurance claims. It has a role-filtered document Q&A path and a preliminary assessment path. The latter uses deterministic Python functions for policy checks and repair arithmetic, retrieves supporting policy/SOP passages, and combines two structured AI specialist outputs. A separate persistent LangGraph workflow pauses for a human review decision and records the audit trail. It does not settle claims, and I distinguish model interpretation from authoritative tool results.”

This describes repository behavior. Add your actual personal contribution and motivation separately; Git history does not establish which portions you authored or how a team divided the work.

## Concepts to understand

| Concept | Beginner explanation | Be ready to explain technically |
|---|---|---|
| RAG | Search documents before answering | Retrieval, metadata authorization, context formatting, generation and citation validation are separate stages |
| Embeddings vs BM25 | Meaning similarity versus term matching | Dense provider embeddings, filtered similarity search, lexical tokenization and corpus statistics |
| RRF | Combine ranked search lists | Sum reciprocal ranks with constant 60; deduplicate chunk IDs; avoid mixing incompatible score scales |
| Tool calling | Model requests a named Python operation | Tool schema, argument validation, execution and tool-call-ID response matching |
| Workflow vs agent | Fixed sequence versus model-chosen next tools | The API graph is fixed; the separate assistant has a bounded model loop |
| Supervisor | A coordinator collects specialist findings | Sequential function calls, distinct prompts, typed outputs; no dynamic agent negotiation |
| TypedDict vs Pydantic | State description versus runtime input checking | Graph state annotations do not validate like Pydantic request models |
| Checkpoint | A stored workflow snapshot | SQLite saver, thread namespace and interrupt/resume; not the same as chat history |
| Idempotency | Repeating a request has one intended effect | Duplicate guard and cache reuse do not establish concurrent-safe idempotency |
| Transaction | A group of database changes succeeds together | Review row/audit transactions exist, but graph/business persistence has failure windows |
| Authentication vs authorization | Who you are versus what you may access | API key determines identity; role/session/metadata checks limit operations/documents |
| Decimal | Predictable base-10 financial arithmetic | Parse from strings, round half-up at output; float conversion remains in response/variance calculations |
| Faithfulness vs correctness | Supported by context versus fully correct answer | A citation ID can be valid while the claim is unsupported; judge score is imperfect |
| Mocking | Replace a dependency to force a situation | Tests can prove guards without relying on stochastic provider behavior |

## Likely interview questions

**Why not let the LLM calculate coverage and repair cost?**

The tools encode date checks, policy-type exclusions and rate-card arithmetic. This gives repeatable results for fixed inputs and makes branch decisions inspectable. The model helps interpret excerpts; it does not replace deterministic coverage. `lookup_policy_coverage()` still has simplified domain rules, so this is not complete adjudication.

**Is this actually multi-agent?**

It has two prompt-specialized model invocations coordinated by `supervise_specialists()`. They share a model configuration but receive different tasks, evidence and schemas. “Bounded sequential specialist coordination” is precise. There is no autonomous planning supervisor, parallel execution or peer dialogue.

**Does a citation guarantee the answer is true?**

No. `answer_question()` checks recognized IDs against retrieved chunks. It cannot prove that every statement is entailed. The separate faithfulness evaluator asks an LLM judge; it is useful evidence, not proof.

**How is restricted content kept away from the model?**

The API derives identity from its configured key and binds session ownership. The service builds trusted access filters; dense retrieval filters in Chroma, BM25 filters before ranking, and the generation service rechecks metadata. Historical chunks are reviewer-only. The UI persona switch is a demo limitation and must be replaced for production.

**Why use hybrid if dense has higher saved recall?**

Hybrid combines complementary rankings and has the highest saved MRR on the small golden set. Dense has higher saved recall. The evidence supports a tradeoff, not universal hybrid superiority. A fresh representative benchmark should guide future choice.

**What persists after restart?**

Local vector index, SQLite checkpoints, submitted reports, reviews and audit events. Not API sessions, chat history or the last-50 assessment cache. There is no public assessment-resume endpoint, while reviewer decisions explicitly resume a paused review graph.

**What happens if two officers submit simultaneously?**

There is a race between active-review check and insertion. The lock is released during assessment and there is no unique active-review constraint. I would add a transaction/constraint and idempotency design, plus tests for concurrency and crash windows. That is a proposed improvement, not currently solved.

**What does approval do?**

It records `approved_for_progression`, the reviewer and an audit event. It preserves the preliminary recommendation and does not change the seeded claim or authorize payment. Business progression and coverage are separate concepts.

**What would you improve first?**

For demo correctness: final routing/error semantics and tests around them. For shared hosting: real user identity, restricted API destination, review consistency/idempotency, dependency reproducibility and shared state. Then improve source alignment, semantic evidence checks and evaluation breadth.

**Which challenges did you overcome?**

Use verifiable examples: later code adds explicit theft/fire estimate basis, separates system gaps from missing documents, returns stored reports to reviewers, and reuses cached assessments. These changes appear in HEAD and `test_phase1_fixes.py`. Describe your personal debugging process only if you actually recall it; this guide does not invent a narrative.

## Important code snippets

These excerpts are copied from the named functions; surrounding code supplies validation and return handling.

### Rank fusion

From [retrieval/hybrid.py](../../src/knowledgehub/retrieval/hybrid.py), `rrf()`:

```python
for rank, doc in enumerate(ranking, 1):
    cid = chunk_id(doc)
    scores[cid] = scores.get(cid, 0) + 1 / (k + rank)
    docs[cid] = doc
```

Each list contributes ranking evidence. `chunk_id()` is the deduplication key; `k` defaults to 60.

### Deterministic money calculation

From [claims/estimation.py](../../src/knowledgehub/claims/estimation.py), `calculate_repair_estimate()`:

```python
subtotal = (
    parts_total + labour_total
) * severity_multiplier

tax_rate = money(rate_card["tax_rate"])
tax = subtotal * tax_rate
total = subtotal + tax
```

Explain that these are Decimal values at this point, and that this is repair arithmetic rather than payable-settlement calculation.

### Human review continuation

From [workflows/review.py](../../src/knowledgehub/workflows/review.py), `decide()`:

```python
snapshot = GRAPH.get_state({'configurable': {'thread_id': row['thread_id']}})
if not snapshot.next:
    raise ValueError('Review checkpoint is not paused')
result = GRAPH.invoke(Command(resume=decision.model_dump()), config={'configurable': {'thread_id': row['thread_id']}})
```

The saved thread is resumed with validated decision data. The function separately updates review/audit rows; those operations are not one atomic commit with graph persistence.

### Authorization before model context

From [generation/service.py](../../src/knowledgehub/generation/service.py), `answer_question()`:

```python
docs = [
    doc for doc in docs
    if metadata_matches(doc.metadata, filters)
]
```

This defense-in-depth check runs after filtered retrieval and before context construction. It relies on trusted filter construction and correct document metadata.

## Achievements worth highlighting

- Separation of authoritative facts/calculations from model interpretation, visible in tool contracts and specialist coordination.
- End-to-end evidence provenance from metadata/PDF page to chunk IDs and UI excerpts.
- Role-aware retrieval plus session isolation, with explicit tests of those boundaries.
- Actual interrupt/resume workflow and durable human-decision audit, beyond a simple chat interface.
- Controlled degraded behavior, including citation-preserving generation-unavailable responses and explicit specialist fallback modes.
- Honest evaluation of multiple retrieval approaches, including cases that should abstain.

Avoid unsupported claims such as “production-ready,” “zero hallucination,” “fully autonomous multi-agent platform,” “all unit tests run offline,” “automatic claims settlement,” or measured efficiency gains absent from repository evidence.
