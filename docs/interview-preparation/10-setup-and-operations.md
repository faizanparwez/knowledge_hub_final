# 10. Setup, configuration and operations

## Local setup

Run commands from `knowledge_hub_final/`, the directory containing `pyproject.toml`. The checked-in minimum Python version is 3.11. Use the project's working environment where available; this audit found a runnable `.venv` even though the generic Windows `python`/`py` aliases were inaccessible.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
```

For a new setup only, copy `.env.example` to `.env` and fill its values privately. Preserve an existing `.env`. The package metadata does not declare the runtime dependencies, so editable install alone is not sufficient; `requirements.txt` supplies them. Dependencies use lower bounds without a lockfile. Some exploratory notebooks need extra Jupyter/experimental dependencies not listed there.

```powershell
# Builds/updates the local vector index and calls embedding provider
python -m scripts.ingest_all

# Terminal 1
python -m uvicorn knowledgehub.api.app:app --reload

# Terminal 2
python -m streamlit run src/knowledgehub/streamlit_app.py
```

`--reload` is the documented development mode, not evidence of a production hosting setup. Inspect `/health` and a real request separately: key presence and an index count do not prove the selected model works.

## Environment configuration

| Variable | Reader / effect |
|---|---|
| `GOOGLE_API_KEY` | Provider configuration; explicitly checked by specialists and health; required for live AI/embedding paths |
| `OFFICER_API_KEY` | API static `officer_001` identity and Streamlit officer persona |
| `REVIEWER_API_KEY` | API static `reviewer_001` identity and Streamlit reviewer persona |
| `KNOWLEDGEHUB_CHAT_MODEL` | `generation/model.py::llm`; default configured string `gemini-3.5-flash-lite` |
| `KNOWLEDGEHUB_SPECIALIST_MODEL` | Specialist model constructor; same default string |
| `KNOWLEDGEHUB_API_URL` | UI API URL default `http://127.0.0.1:8000`; editable in sidebar |
| `KNOWLEDGEHUB_CHECKPOINT_DB` | Assessment SQLite file; not shown in `.env.example` |
| `KNOWLEDGEHUB_REVIEW_DB` | Review/audit/checkpoint file; not shown in `.env.example` |

Older notes mention `GEMINI_API_KEY` provider support. The application health/specialist checks explicitly use `GOOGLE_API_KEY`; use that documented application setting instead of assuming equivalent behavior across every path.

API identities are read on import; chat model and assessment graph are cached. Restart processes after configuration changes. Review DB is opened at import, assessment DB lazily on graph creation. Relative review-DB override paths depend on the working directory; use explicit paths for isolated verification.

## Persistence and restart

- Chroma lives under `storage/chroma_db`, outside source control's normal tracked set.
- Assessment checkpoints default to `data/checkpoints/day36.sqlite`.
- Review/audit/checkpoints default to `data/checkpoints/day37_reviews.sqlite`.
- Chat sessions/history and recent assessment cache disappear on API restart. Recreate knowledge sessions; a submitted review remains in its database.
- In-memory corpus and structured-data caches do not automatically refresh after file/index changes.

`reset_demo.ps1` deletes the named default checkpoint database/WAL/SHM files. Stop the backend and run it from the project root only when intentionally discarding runtime assessment/review/audit history. It leaves seeded JSON and Chroma intact, does not target custom environment override locations, and is not a backup or recovery tool. It was inspected but not executed during this documentation task.

## Deployment status

No Dockerfile, container-compose definition, CI pipeline, infrastructure manifests, migration system or production deployment configuration was found in the inspected project files. The documented deployment is local FastAPI + Streamlit + local storage + external Gemini.

Before proposing a hosted system, address actual identity/session management, API-destination control, secrets provisioning, TLS, shared durable state, review transaction correctness, backups/retention and dependency reproducibility. Then measure latency/concurrency and decide whether model work needs a job queue. These are proposed deployment requirements, not existing features.

## Demo troubleshooting

| Symptom | Check |
|---|---|
| Cannot import `knowledgehub` | Activate correct environment, install editable package, run from root |
| Generic Python command fails | Use the known working `.venv/Scripts/python.exe`; do not infer project syntax failure |
| Missing key warning / 401 | Configure distinct nonempty role keys; restart API and UI; never print values |
| Empty/unavailable index | Inspect `get_collection_status`; ingest with working provider configuration |
| Fallback specialist | Read `fallback_reason`; distinguish no passages, missing key and provider error type |
| Invalid session after restart | Start a new knowledge session |
| Cannot resubmit case | Check active pending/awaiting-information review; no reopen endpoint currently exists |
| Old displayed records | Refresh relevant UI cache; restart cached readers after controlled dataset changes |
| Retrieval unexpectedly empty with date filter | Document metadata dates are null; structured policy dates are a different dataset |

Sources: [root runbook](../../README.md), [environment template](../../.env.example), [packaging](../../pyproject.toml), [reset script](../../reset_demo.ps1).
