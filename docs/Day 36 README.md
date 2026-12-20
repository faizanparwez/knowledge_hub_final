# Day 36: LangGraph Claim Assessment Workflow

## Objective and scope
Turn the Day 35 deterministic claims-tool demo into a repeatable, auditable preliminary assessment. This is a LangGraph *workflow*, not a relationship knowledge graph. Every assessment requires human review; no automated approval or settlement occurs.

## Architecture

- `src/knowledgehub/workflows/claim_assessment.py`: typed `AssessmentState`, six separately testable nodes, conditional early exit, recursion limit, SQLite checkpointer, safe node-level execution trace, `run_assessment` service.
- `src/knowledgehub/api/app.py`: authenticated `POST /claims/{claim_id}/preliminary-assessment`; existing Day 34 knowledge routes remain.
- `tests/unit/test_day36.py`: five focused tests for unknown claim, expired policy, missing evidence, ready-for-review route, and preserving authoritative claim facts.
- `notebooks/day36_demo.ipynb`: normal claim, inactive policies, unknown claim, missing-evidence route, graph and trace, checkpoint retrieval, API walkthrough.

## Execution flow

1. **load_claim** calls `get_claim_details`; unknown IDs produce `CLAIM_NOT_FOUND` and terminate.
2. **check_policy** calls `lookup_policy_coverage` using authoritative claim fields.
3. **retrieve_evidence** uses hybrid retrieval with trusted role-derived access filters.
4. **calculate_estimate** uses the deterministic rate card, producing an indicative estimate.
5. **route_assessment** derives status from structured fields, not LLM prose.
6. **prepare_assessment** creates the report, citations, uncertainty, missing-information list, estimate and recommendation.

Inactive policy takes precedence (`needs_review`). Otherwise missing mandatory data or evidence routes to `needs_information`; otherwise `ready_for_human_review`. Coverage `needs_review` and workflow `ready_for_human_review` can coexist: the latter means a human has a preliminary packet to review, not that coverage was approved.

## Environment and installation

The project uses a `src` layout and Windows virtual environment. From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install langgraph langgraph-checkpoint-sqlite
$env:PYTHONPATH = (Resolve-Path .\src).Path
python -m pytest tests/unit/ -v
python -m uvicorn knowledgehub.api.app:app --reload
```

The temporary `PYTHONPATH` assignment makes `src/knowledgehub` importable in the current PowerShell session. If the repository has a configured build backend, an editable installation is an alternative.

In Swagger (`http://127.0.0.1:8000/docs`), authorize using the existing `X-API-Key` and call `POST /claims/CLM-1004/preliminary-assessment`.

## Checkpoints and trace

The SQLite checkpointer stores graph state in `data/checkpoints/day36.sqlite` relative to the **repository root**, not the notebook working directory. In a `src` layout, the default path can be computed using:

```python
from pathlib import Path
project_root = Path(__file__).resolve().parents[3]
db = project_root / 'data' / 'checkpoints' / 'day36.sqlite'
```

`KNOWLEDGEHUB_CHECKPOINT_DB` can override this path. Restart FastAPI and the notebook kernel after changing checkpoint configuration because the graph and connection are cached. A unique execution ID is returned; the checkpoint thread ID is `<authenticated-user-id>:<execution-id>`. Avoid exposing checkpoint lookup to other users without authorization.

Trace entries include node name, duration, status and safe summary, not full claim details or API keys.

## Verified outcomes (reported local run)

| Test / scenario | Result |
|---|---|
| Unit regression suite | 55 passed (50 existing + 5 new) |
| CLM-1004 | `ready_for_human_review`; coverage `needs_review`; eight citations; indicative estimate INR 29,500; all six nodes |
| CLM-1005 and CLM-1007 | Inactive policy, `not_covered`, routed to `needs_review`; all six nodes |
| CLM-9999 | `CLAIM_NOT_FOUND`; exits after `load_claim` |
| Empty evidence (direct routing test) | `needs_information` with `authoritative_policy_evidence` |
| FastAPI | Structured response including execution ID and six-node trace |
| SQLite persistence | API checkpoint read from notebook after kernel restart |
| Demonstration notebook | All cells passed in user's environment |

## Limitations and follow-up

- Citation IDs demonstrate accessible retrieved chunks, **not proof** that evidence is relevant to the claim. Add document-policy alignment and evidence sufficiency checks before relying on routing in real assessments.
- Missing-evidence routing was tested directly; simulate an empty retrieval result end to end as an additional integration test.
- Current error handling returns safe error codes but could be expanded to preserve diagnostics securely without leaking sensitive details.
- SQLite is suitable for a local demo; production needs a supported durable checkpointer, authorization, retention policies, and controlled access to trace/state.
- The implementation is preliminary. Day 37 should introduce specialist review and human-in-the-loop decision capture, keeping human decisions distinct from model recommendations.

## Documentation convention

Keep the **main `README.md` concise** with a day-by-day overview. Maintain this document as the detailed Day 36 record at `docs/day36/README.md`. The earlier `DAY36_README.md` included in the implementation ZIP was a **setup draft**; replace it with this verified final version rather than maintaining two competing Day 36 documents.
