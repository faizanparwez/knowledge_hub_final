# 05. Data design and persistent human review

## Three storage responsibilities

1. **JSON source records:** authoritative synthetic claim/policy facts and calculation inputs, read via `claims/repository.py`.
2. **Chroma:** searchable document text, metadata and embeddings, managed by `ingestion/indexer.py`.
3. **SQLite:** assessment checkpoints and review checkpoints/business records. No current relational claim-registration database is used.

## Logical relationships

```mermaid
erDiagram
    POLICY_RECORD ||--o{ CLAIM_RECORD : policy_number
    DOCUMENT ||--o{ POLICY_RECORD : document_id
    DOCUMENT ||--o{ CHUNK : document_id
    CLAIM_RECORD ||--o{ REVIEW : claim_id
    REVIEW ||--o{ AUDIT_EVENT : review_id
    REVIEW ||--|| REVIEW_THREAD : thread_id
```

These are application-level associations, not enforced cross-store foreign keys. The current fixture happens to have one claim per policy, but the lookup design permits reuse of a policy. Historical documents are examples with `HIST-*` IDs, not a relational history table for current `CLM-*` records.

## JSON and chunk schemas

| Entity | Fields / shape | Consumer |
|---|---|---|
| Claim | `claim_id`, `policy_number`, `incident_date`, `claim_status`, `vehicle_type`, `damage_type`, `severity`, `reported_description`, `estimated_damage_amount`, `assigned_team`, `evidence_present[]`, `evidence_missing[]` | `get_claim_details`, workflow, UI |
| Policy | `policy_number`, `policy_type`, `document_id`, `effective_date`, `expiry_date`, nullable `cancelled_effective_date`, `insured_declared_value`, `deductible_inr`, `status` | coverage and API enrichment |
| Coverage rules | `rule_set_id`, `rules[]` with `rule_id`, `condition`, `result`, `reason`, plus `implementation_note` | coverage selects rule IDs and reads explanations |
| Rate card | `rate_card_id`, `currency`, `version`, `damage_types` mapping parts/hours, labour-rate and severity mappings, `tax_rate`, `calculation_note` | Decimal estimate function |
| Document metadata | ID, source type, title, version, department, access level, optional dates, PDF/TXT paths | ingestion and authorization |
| Chroma chunk | Text/vector plus metadata including source, page, document ID and deterministic chunk ID | retrieval and citations |

Metadata dates are currently null in the document mapping. Requesting an effective-date filter therefore rejects documents lacking that date. This is distinct from populated effective/expiry dates in structured policy records. `metadata_matches()` checks document effective date only; it does not implement a complete document-version validity interval.

## SQLite application DDL

`workflows/review.py::init_db()` creates these tables in `data/checkpoints/day37_reviews.sqlite` (override: `KNOWLEDGEHUB_REVIEW_DB`). Initialization runs at module import.

| Table | Columns and constraints |
|---|---|
| `reviews` | `review_id TEXT PRIMARY KEY`; required `claim_id`, `officer_id`, `thread_id TEXT UNIQUE`, `original_recommendation`, `rationale`, `evidence_json`, `status`, `created_at`, `updated_at`; nullable `human_decision`, `final_recommendation`, `reviewer_id`, `reason`, `missing_json`; all other columns TEXT |
| `audit` | `id INTEGER PRIMARY KEY AUTOINCREMENT`; required TEXT `review_id`, `claim_id`, `actor_id`, `new_status`, `decision`, `timestamp`; nullable TEXT `old_status`, `reason` |

`rationale` stores the full serialized report, not merely a one-line explanation. Evidence and missing items are JSON strings in TEXT fields. Dates are UTC ISO strings from `now()`. No explicit foreign keys, status CHECK constraints, migration framework or claim/status lookup indexes are created by this DDL. Primary/unique constraints exist as shown.

`SqliteSaver` manages additional checkpoint tables. Their exact installed-library schema is not defined in application code; do not invent a stable project-owned checkpoint schema. Assessment and review use separate default SQLite files. `check_same_thread=False` allows the shared connection to be used across threads; surrounding locks provide application-level serialization.

## Submission and review lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending_review: Officer submits a report
    pending_review --> approved_for_progression: Reviewer approve
    pending_review --> overridden: Reviewer override with reason and recommendation
    pending_review --> open_awaiting_information: Reviewer requests missing items
    approved_for_progression --> [*]
    overridden --> [*]
    note right of open_awaiting_information
        No evidence upload or reopen transition exists
    end note
```

`submit_for_review()` checks for an existing `pending_review` or `open_awaiting_information` record for the claim. It reuses a recent server-generated report only when execution ID, officer and claim match. Otherwise it runs a fresh officer assessment. It rejects an assessment whose final status is `error`.

It then inserts the review and a `submit` audit event in a transaction. A separate graph starts with a fresh review thread ID. Its single node `await_reviewer()` calls `interrupt()` with review/claim/recommendation/evidence, so the saver persists a paused workflow.

`Decision.validate_decision()` allows:

- `approve`: no extra required field; keeps the original recommendation.
- `override`: nonblank reason and nonblank replacement recommendation, trimmed. The API accepts any nonblank replacement string; the UI offers a narrower list.
- `request_more_information`: at least one nonblank missing item, trimmed; keeps the original recommendation.

`decide()` requires an existing pending review, rejects the same actor as submitter, checks that the graph is paused, and resumes it with `Command(resume=decision.model_dump())`. It verifies the returned decision value, then updates the business row and inserts an audit event in one transaction. Repeating a decision is rejected. A reviewer can approve progression despite an unfavorable preliminary coverage result; no rule blocks that choice.

`list_reviews()` decodes JSON fields, falls back safely if individual stored JSON fields are malformed, sorts newest first and defaults to 100 rows. `case_audit()` returns ordered audit events for a claim; it does not include all assessment executions or every chat turn.

## Transaction and concurrency limits

- Submission checks for an active review, releases the lock to obtain an assessment, then reacquires it for insertion without rechecking. Concurrent submissions can both pass. There is no unique active-review constraint or idempotency key.
- Business insert/audit commit occurs before graph initialization. A graph failure can leave a review row without a paused checkpoint.
- Decision resumes the graph before the business update/audit transaction. A failure between them can leave inconsistent states.
- Locks coordinate one Python process only. They do not establish multi-worker correctness.
- An information request ends the paused graph and blocks resubmission via the active-review guard. Completion requires a future explicit reopen/evidence-received design.

These are source-derived failure windows, not reproduced incident reports. See [backlog](12-findings-and-backlog.md) for proposed fixes.

Sources: [review service and DDL](../../src/knowledgehub/workflows/review.py), [structured fixtures](../../data/structured_data/claims.json), [metadata](../../data/metadata/document_metadata.json).
