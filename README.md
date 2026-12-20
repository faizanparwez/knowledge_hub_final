# Northstar Assurance | KnowledgeHub

A motor-insurance **knowledge assistant and preliminary claims workbench** built with **FastAPI**, **Streamlit**, **LangGraph**, **ChromaDB**, and **Google Gemini** for training and demonstration.

> **Training disclaimer:** All claims, policies, SOPs, and repair rates are synthetic. Preliminary assessments and estimates never approve or settle a claim—human review is always required.

---

## How it works

```mermaid
flowchart LR
    UI["Streamlit UI"] -->|X-API-Key| API["FastAPI Backend"]
    API --> RAG["Hybrid RAG (Dense + BM25 + RRF)"]
    API --> WF["LangGraph Preliminary Assessment"]
    WF --> T1["get_claim_details"]
    WF --> T2["lookup_policy_coverage"]
    WF --> T3["calculate_repair_estimate"]
    WF --> S1["Policy Specialist (Gemini / Fallback)"]
    WF --> S2["Evidence Specialist (Gemini / Fallback)"]
    API --> REV["LangGraph Human Review (interrupt/resume)"]
    REV --> DB["SQLite Checkpoints & Audit Trail"]
    RAG --> CHROMA["ChromaDB Vector Store"]
```

### Roles & access (2 demo identities)

| Role | User ID | Knowledge Access | Actions |
| --- | --- | --- | --- |
| **Claims Officer** | `officer_001` | Shared Policies & SOPs | Browse 10 read-only claims, run preliminary assessments, submit for human review, view audit timeline |
| **Claims Reviewer** | `reviewer_001` | Policies, SOPs & Historical Claims | Review submitted assessments, approve / override / request more information, view audit timeline |

### Key data guarantee

- The **10 registered claims** live in `data/structured_data/claims.json` and are **read-only**.
- Runtime assessments, review decisions, and audit events are written **only** to `data/checkpoints/*.sqlite`.

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies & local package
pip install -r requirements.txt
pip install -e . --no-deps

# 3. Configure .env (copy from template and fill in your keys)
Copy-Item .env.example .env

# 4. Build the local ChromaDB vector index (policies, SOPs, historical claims)
python -m scripts.ingest_all

# 5. Terminal 1 — Start FastAPI backend
python -m uvicorn knowledgehub.api.app:app --reload

# 6. Terminal 2 — Start Streamlit UI
python -m streamlit run src/knowledgehub/streamlit_app.py
```

### Reset before a demo / showcase

Stop FastAPI, then run:

```powershell
.\reset_demo.ps1
```

This deletes `data/checkpoints/day36.sqlite*` and `data/checkpoints/day37_reviews.sqlite*` while leaving all 10 claims untouched.

### Run tests

```powershell
python -m pytest tests/unit/ -v
```

---

## Project Structure

```text
knowledge_hub_final/
├── .streamlit/config.toml      # UI theme (Northstar navy/slate)
├── data/
│   ├── metadata/               # Document metadata & manifest
│   ├── rag_documents/          # Synthetic policies, SOPs & historical claims (PDF + TXT mirrors)
│   ├── structured_data/        # Read-only claims, policies, coverage rules & rate card
│   └── evaluation/             # Golden RAG questions & evaluation report
├── docs/                       # Day-by-day training notes (Days 32–39)
├── notebooks/                  # Training exploration & demo notebooks
├── scripts/ingest_all.py       # PDF ingestion & ChromaDB indexing script
├── src/knowledgehub/
│   ├── agents/                 # Gemini tool-calling assistant (Day 35)
│   ├── api/app.py              # Authenticated FastAPI server
│   ├── claims/                 # Schemas, read-only repo, coverage & repair estimate tools
│   ├── conversation/           # In-memory chat history & follow-up query contextualizer
│   ├── evaluation/             # Retrieval & faithfulness evaluation scripts
│   ├── generation/             # Grounded RAG prompt, model loader & answer service
│   ├── ingestion/              # PDF loader, normalizer, chunker & Chroma indexer
│   ├── retrieval/              # Dense, BM25, RRF hybrid & optional cross-encoder reranker
│   ├── security/               # Role-based access filters
│   ├── workflows/              # LangGraph assessment, specialists & human review
│   ├── reliability.py          # Bounded retry helper for transient LLM failures
│   └── streamlit_app.py        # Northstar Assurance Streamlit workbench
├── tests/                      # Unit & integration tests
├── .env.example                # Environment variable template
├── pyproject.toml              # Package & pytest config
├── requirements.txt            # Python dependencies
└── reset_demo.ps1              # Clear local review & assessment DBs before demos
```

---

## Environment Variables (`.env`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `GOOGLE_API_KEY` | Yes (for live AI) | Gemini embeddings, RAG answers & specialists (deterministic fallback works without it) |
| `OFFICER_API_KEY` | Yes | Demo API key for `officer_001` |
| `REVIEWER_API_KEY` | Yes | Demo API key for `reviewer_001` |
| `KNOWLEDGEHUB_CHAT_MODEL` | No | Default: `gemini-3.5-flash-lite` |
| `KNOWLEDGEHUB_SPECIALIST_MODEL` | No | Default: `gemini-3.5-flash-lite` |
| `KNOWLEDGEHUB_API_URL` | No | Default: `http://127.0.0.1:8000` |

---

## Core API Endpoints

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | API, Gemini key, and ChromaDB status |
| `GET` | `/me` | Any | Current authenticated user & role |
| `GET` | `/claims` | Any | Read-only claims enriched with policy info |
| `GET` | `/claims/{claim_id}` | Any | Single claim + policy lookup |
| `GET` | `/policies` | Any | Read-only policies list |
| `POST` | `/claims/{claim_id}/preliminary-assessment` | Any | Run LangGraph assessment (3 tools + 2 specialists) |
| `POST` | `/claims/{claim_id}/submit-for-review` | Officer | Submit assessment to Human Review queue |
| `GET` | `/reviews?status=...` | Reviewer | List reviews (includes full `preliminary_report`) |
| `POST` | `/reviews/{review_id}/decision` | Reviewer | `approve`, `override`, or `request_more_information` |
| `GET` | `/cases/{case_id}/audit` | Any | Durable review & decision audit timeline |
| `POST` | `/knowledge/session` | Any | Create a role-scoped chat session |
| `POST` | `/knowledge/query` | Any | Grounded hybrid RAG Q&A with citations |

---

## Suggested Showcase Scenarios

- **`CLM-1004`** (Comprehensive, Front Bumper): Active coverage, `needs_review`, plus a variance flag comparing claimed `₹42,000` vs. rate-card `₹29,500`.
- **`CLM-1002`** (Third-Party Only, Front Bumper): Deterministic `not_covered` (`TP-OWN-001`).
- **`CLM-1007`** (Cancelled Policy, Front Fender): Inactive policy on incident date (`CANCEL-001`).
- **`CLM-1008`** (Theft): Flags total-loss / IDV valuation instead of a repair quote, plus missing documents.
- **Knowledge Assistant RBAC**: Ask about `HIST-004` as **Claims Officer** (denied/insufficient evidence) vs. **Claims Reviewer** (grounded answer with citation).
