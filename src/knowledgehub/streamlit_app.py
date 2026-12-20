"""Northstar Assurance | KnowledgeHub Streamlit UI.

Run from the project root (`knowledge_hub_final`):
    python -m streamlit run src/knowledgehub/streamlit_app.py
"""
from __future__ import annotations

import html
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)

st.set_page_config(
    page_title="Northstar KnowledgeHub",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2.5rem;
        max-width: 1280px;
    }
    .ns-hero {
        background: linear-gradient(135deg, #0F2D42 0%, #1B4965 60%, #2C6E91 100%);
        color: #FFFFFF;
        padding: 1.2rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 1.1rem;
        box-shadow: 0 4px 14px rgba(15, 45, 66, 0.14);
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
        flex-wrap: wrap;
    }
    .ns-hero h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        letter-spacing: -0.01em;
        color: #FFFFFF;
    }
    .ns-hero p {
        margin: 0.25rem 0 0 0;
        font-size: 0.9rem;
        color: #D7E8F2;
    }
    .ns-hero-badges {
        display: flex;
        gap: 0.45rem;
        flex-wrap: wrap;
    }
    .ns-pill {
        display: inline-block;
        padding: 0.24rem 0.68rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.01em;
        white-space: nowrap;
    }
    .ns-pill-hero {
        background: rgba(255, 255, 255, 0.16);
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 0.28);
    }
    .ns-pill-ok { background: #E3F5EC; color: #11613B; border: 1px solid #B7E4CC; }
    .ns-pill-warn { background: #FFF4E0; color: #8A5300; border: 1px solid #F6D8A4; }
    .ns-pill-danger { background: #FDE8E8; color: #9B1C1C; border: 1px solid #F8B4B4; }
    .ns-pill-info { background: #E5F0F8; color: #164463; border: 1px solid #BDD7EA; }
    .ns-pill-muted { background: #ECEFF3; color: #475569; border: 1px solid #D5DCE4; }
    .ns-kpi {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 0.9rem 1rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.5rem;
    }
    .ns-kpi-label {
        font-size: 0.78rem;
        color: #64748B;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    .ns-kpi-value {
        font-size: 1.35rem;
        font-weight: 700;
        color: #0F2D42;
        margin-top: 0.22rem;
    }
    .ns-kpi-sub {
        font-size: 0.78rem;
        color: #64748B;
        margin-top: 0.15rem;
    }
    .ns-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.85rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
    }
    .ns-card-title {
        font-size: 0.98rem;
        font-weight: 700;
        color: #0F2D42;
        margin-bottom: 0.45rem;
    }
    .ns-excerpt {
        background: #F8FAFC;
        border-left: 3px solid #1B4965;
        border-radius: 0 8px 8px 0;
        padding: 0.65rem 0.85rem;
        margin-bottom: 0.55rem;
        font-size: 0.86rem;
        color: #1E293B;
    }
    .ns-excerpt-meta {
        font-size: 0.76rem;
        font-weight: 600;
        color: #1B4965;
        margin-bottom: 0.25rem;
    }
    .ns-timeline-item {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #1B4965;
        border-radius: 0 10px 10px 0;
        padding: 0.7rem 0.95rem;
        margin-bottom: 0.5rem;
    }
    .ns-sidebar-box {
        background: #F1F5F9;
        border: 1px solid #DCE4EC;
        border-radius: 10px;
        padding: 0.7rem 0.8rem;
        margin-top: 0.5rem;
        margin-bottom: 0.6rem;
        font-size: 0.82rem;
        color: #334155;
    }
    .ns-cite-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.35rem;
        margin-top: 0.45rem;
        margin-bottom: 0.2rem;
    }
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 0.75rem 0.9rem;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Formatting & Badge Helpers
# ---------------------------------------------------------------------------
ROLE_META = {
    "Claims Officer": {
        "user_id": "officer_001",
        "role": "claims_officer",
        "env_var": "OFFICER_API_KEY",
        "access": "Shared Policies & SOPs",
        "actions": "Run preliminary assessments & submit claims for human review.",
    },
    "Claims Reviewer": {
        "user_id": "reviewer_001",
        "role": "claims_reviewer",
        "env_var": "REVIEWER_API_KEY",
        "access": "Policies, SOPs & Historical Claims",
        "actions": "Inspect submitted assessments and approve, override, or request info.",
    },
}

NAV_PAGES_OFFICER = [
    "Claims Dashboard",
    "Preliminary Assessment",
    "Knowledge Assistant",
    "Audit Timeline",
]
NAV_PAGES_REVIEWER = [
    "Claims Dashboard",
    "Human Review",
    "Knowledge Assistant",
    "Audit Timeline",
]

OVERRIDE_RECOMMENDATIONS = [
    "ready_for_human_review",
    "needs_review",
    "needs_information",
]

ESTIMATE_BASIS_LABELS = {
    "rate_card_repair_estimate": "Rate-Card Repair Estimate",
    "total_loss_valuation_required": "Total Loss / Valuation Required",
    "inspection_allowance_only": "Inspection Allowance Only",
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def display_value(value) -> str:
    if value is None or value == "" or value == [] or value == {}:
        return "Not available"
    if isinstance(value, (list, tuple)):
        return ", ".join(map(str, value)) or "Not available"
    if isinstance(value, dict):
        return ", ".join(f"{k}: {display_value(v)}" for k, v in value.items())
    return str(value)


def friendly(value) -> str:
    text = display_value(value)
    return text.replace("_", " ").strip().title() if text != "Not available" else text


def money(value) -> str:
    try:
        return f"₹{float(value):,.2f}"
    except (ValueError, TypeError):
        return "Not available"


def money_short(value) -> str:
    try:
        return f"₹{float(value):,.0f}"
    except (ValueError, TypeError):
        return "—"


def format_timestamp(raw: str | None) -> str:
    if not raw:
        return "—"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return str(raw)


def badge_html(label: str, variant: str = "muted") -> str:
    return f'<span class="ns-pill ns-pill-{variant}">{esc(label)}</span>'


def status_variant(status: str | None) -> str:
    s = (status or "").lower()
    if s in {"active", "approved_for_progression", "approve", "ok", "llm", "ready"}:
        return "ok"
    if s in {"not_covered", "cancelled", "expired", "error", "overridden", "override"}:
        return "danger"
    if s in {
        "needs_review",
        "needs_information",
        "pending_review",
        "pending_documents",
        "escalated",
        "open_awaiting_information",
        "request_more_information",
        "fallback",
        "high_variance_review_sop_004",
    }:
        return "warn"
    if s in {"ready_for_human_review", "under_review", "registered", "submit"}:
        return "info"
    return "muted"


def kpi_card(label: str, value: str, sub: str = "") -> str:
    sub_html = f'<div class="ns-kpi-sub">{esc(sub)}</div>' if sub else ""
    return (
        f'<div class="ns-kpi">'
        f'<div class="ns-kpi-label">{esc(label)}</div>'
        f'<div class="ns-kpi-value">{esc(value)}</div>'
        f"{sub_html}</div>"
    )


def claim_option_label(claim: dict) -> str:
    return (
        f"{claim.get('claim_id', 'CLM')} · {friendly(claim.get('damage_type'))} "
        f"({friendly(claim.get('severity'))}) · {friendly(claim.get('vehicle_type'))} · "
        f"{money_short(claim.get('estimated_damage_amount'))}"
    )


# ---------------------------------------------------------------------------
# Sidebar & API Client
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🛡️ Northstar Assurance")
    st.caption("Claims & Knowledge Workbench")

    role = st.radio(
        "Active role",
        list(ROLE_META.keys()),
        help="Switch between the two demo personas configured in .env.",
    )
    meta = ROLE_META[role]
    key = os.getenv(meta["env_var"], "")

    st.markdown(
        f'<div class="ns-sidebar-box">'
        f'<strong>User:</strong> <code>{esc(meta["user_id"])}</code><br>'
        f'<strong>Access:</strong> {esc(meta["access"])}<br>'
        f'<strong>Scope:</strong> {esc(meta["actions"])}'
        f"</div>",
        unsafe_allow_html=True,
    )

    nav_pages = NAV_PAGES_OFFICER if role == "Claims Officer" else NAV_PAGES_REVIEWER
    if st.session_state.get("active_page") not in nav_pages:
        st.session_state["active_page"] = nav_pages[0]

    page = st.radio(
        "Workspace",
        nav_pages,
        key="active_page",
    )

    with st.expander("Connection settings", expanded=False):
        base = st.text_input(
            "API URL",
            os.getenv("KNOWLEDGEHUB_API_URL", "http://127.0.0.1:8000"),
        ).rstrip("/")

# Reset identity-scoped state when switching role/key
identity = (role, key)
if st.session_state.get("_identity") != identity:
    for name in (
        "session_id",
        "chat",
        "reviews_cache",
        "reviews_status_loaded",
        "assessment",
        "audit_events",
        "audit_claim_loaded",
        "claims",
        "last_review",
        "health_cache",
    ):
        st.session_state.pop(name, None)
    st.session_state["_identity"] = identity


def api(method: str, path: str, body=None, params=None, *, auth: bool = True, silent: bool = False):
    headers = {}
    if auth:
        if not key:
            if not silent:
                st.warning(f"Missing `{meta['env_var']}` in `.env`.")
            return None
        headers["X-API-Key"] = key
    try:
        response = requests.request(
            method,
            base + path,
            json=body,
            params=params,
            headers=headers,
            timeout=120,
        )
        try:
            data = response.json()
        except ValueError:
            data = {"detail": response.text[:300]}
        if not response.ok:
            if not silent:
                st.error(f"API error ({response.status_code}): {data.get('detail', data)}")
            return None
        return data
    except requests.RequestException as exc:
        if not silent:
            st.error(f"API unavailable at {base}: {exc}")
        return None


def fetch_health(force: bool = False):
    if force or "health_cache" not in st.session_state:
        st.session_state["health_cache"] = api("GET", "/health", auth=False, silent=True)
    return st.session_state.get("health_cache")


def ensure_claims(force: bool = False) -> list[dict]:
    if force or "claims" not in st.session_state:
        result = api("GET", "/claims")
        if result is not None:
            st.session_state["claims"] = result.get("claims", [])
    return st.session_state.get("claims", [])


def select_claim_widget(claims: list[dict], widget_key: str, label: str = "Select claim") -> str | None:
    if not claims:
        return None
    ids = [c["claim_id"] for c in claims]
    by_id = {c["claim_id"]: c for c in claims}
    current = st.session_state.get("selected_claim")
    if current not in ids:
        current = ids[0]
        st.session_state["selected_claim"] = current
    idx = ids.index(current)
    chosen = st.selectbox(
        label,
        options=ids,
        index=idx,
        format_func=lambda cid: claim_option_label(by_id[cid]),
        key=widget_key,
    )
    st.session_state["selected_claim"] = chosen
    return chosen


def navigate_to(target_page: str, claim_id: str | None = None):
    if claim_id:
        st.session_state["selected_claim"] = claim_id
    st.session_state["active_page"] = target_page
    st.rerun()


# Render sidebar system status
health = fetch_health()
with st.sidebar:
    st.divider()
    st.markdown("**System status**")
    if health:
        vs = health.get("vector_store") or {}
        vs_status = vs.get("status", "unknown")
        vs_chunks = vs.get("chunks_indexed")
        llm_ok = bool(health.get("llm_configured"))
        vs_label = (
            f"{vs_chunks} chunks indexed"
            if vs_chunks is not None
            else friendly(vs_status)
        )
        st.markdown(
            f"{badge_html('API Online', 'ok')} "
            f"{badge_html('Gemini Ready' if llm_ok else 'Fallback Only', 'ok' if llm_ok else 'warn')}<br>"
            f'<div style="margin-top:0.35rem;font-size:0.78rem;color:#475569;">'
            f"Vector DB: <strong>{esc(vs_label)}</strong><br>"
            f"Model: <code>{esc(health.get('specialist_model', '—'))}</code>"
            f"</div>",
            unsafe_allow_html=True,
        )
        if vs_status in {"not_indexed", "empty"}:
            st.caption("Run `python -m scripts.ingest_all` to enable policy/SOP RAG retrieval.")
    else:
        st.markdown(badge_html("API Offline", "danger"), unsafe_allow_html=True)
        st.caption("Start FastAPI with `uvicorn knowledgehub.api.app:app --reload`.")
    if st.button("Recheck status", key="recheck_health", use_container_width=True):
        fetch_health(force=True)
        st.rerun()

# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
st.markdown(
    f'<div class="ns-hero">'
    f"<div>"
    f"<h1>Northstar Assurance · KnowledgeHub</h1>"
    f"<p>Motor Insurance Knowledge &amp; Preliminary Claims Workbench · Training Environment</p>"
    f"</div>"
    f'<div class="ns-hero-badges">'
    f'<span class="ns-pill ns-pill-hero">{esc(role)}</span>'
    f'<span class="ns-pill ns-pill-hero">Human Review Mandatory</span>'
    f"</div>"
    f"</div>",
    unsafe_allow_html=True,
)

if not key:
    st.error(
        f"Missing `{meta['env_var']}` in `.env`. Configure `OFFICER_API_KEY` and `REVIEWER_API_KEY`, then restart Streamlit."
    )


# ---------------------------------------------------------------------------
# Reusable Assessment Renderer
# ---------------------------------------------------------------------------
def assessment_view(data: dict, *, show_trace: bool = True):
    report = data.get("preliminary_report") or data
    if not isinstance(report, dict):
        st.warning("Assessment details are unavailable.")
        with st.expander("Technical response"):
            st.json(data)
        return

    estimate = report.get("estimate") or data.get("estimate") or {}
    if not isinstance(estimate, dict):
        estimate = {}
    comparison = report.get("estimate_comparison") or {}
    if not isinstance(comparison, dict):
        comparison = {}
    policy_result = report.get("policy_result") or {}
    if not isinstance(policy_result, dict):
        policy_result = {}
    claim_summary = report.get("claim_summary") or {}
    if not isinstance(claim_summary, dict):
        claim_summary = {}

    recommendation = report.get("recommendation") or report.get("status") or data.get("status")
    recommendation_label = report.get("recommendation_label") or friendly(recommendation)
    coverage = report.get("coverage_result") or data.get("coverage_result")
    policy_active = report.get("policy_status")
    if policy_active is None:
        policy_active = policy_result.get("policy_active_on_date")

    specialist_modes = report.get("specialist_modes") or {}
    specialist = report.get("specialist_findings") or data.get("specialist_findings") or {}
    if not isinstance(specialist, dict):
        specialist = {}
    policy_spec = specialist.get("policy") or {}
    evidence_spec = specialist.get("evidence") or {}

    policy_mode = (
        (specialist_modes.get("policy") or {}).get("mode")
        or (policy_spec.get("mode") if isinstance(policy_spec, dict) else None)
        or "fallback"
    )
    evidence_mode = (
        (specialist_modes.get("evidence") or {}).get("mode")
        or (evidence_spec.get("mode") if isinstance(evidence_spec, dict) else None)
        or "fallback"
    )

    # Banner
    p_badge = badge_html(
        f"Policy AI: {'Live Gemini' if policy_mode == 'llm' else 'Rule Fallback'}",
        status_variant(policy_mode),
    )
    e_badge = badge_html(
        f"Evidence AI: {'Live Gemini' if evidence_mode == 'llm' else 'Rule Fallback'}",
        status_variant(evidence_mode),
    )
    rec_badge = badge_html(recommendation_label, status_variant(coverage if coverage == "not_covered" else recommendation))
    st.markdown(
        f'<div class="ns-card">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">'
        f'<div class="ns-card-title" style="margin:0;">Claim {esc(report.get("claim_id") or data.get("claim_id"))} · Preliminary Assessment</div>'
        f'<div style="display:flex;gap:0.35rem;flex-wrap:wrap;">{rec_badge}{p_badge}{e_badge}</div>'
        f"</div>"
        f'<p style="margin:0.5rem 0 0 0;color:#334155;font-size:0.92rem;">{esc(display_value(report.get("summary") or data.get("summary")))}</p>'
        f"</div>",
        unsafe_allow_html=True,
    )

    # KPI Row
    claimed_amt = comparison.get("claimed_amount", claim_summary.get("estimated_damage_amount"))
    est_basis = estimate.get("estimate_basis") or comparison.get("estimate_basis") or "rate_card_repair_estimate"
    est_total = estimate.get("total")
    if est_basis == "total_loss_valuation_required":
        est_display = "Valuation Req."
        est_sub = "Theft: IDV / total-loss review"
    elif est_basis == "inspection_allowance_only":
        est_display = money_short(est_total)
        est_sub = "Inspection allowance only"
    else:
        est_display = money_short(est_total)
        diff_pct = comparison.get("difference_pct")
        est_sub = (
            f"Claimed vs card: {diff_pct:+.1f}%"
            if isinstance(diff_pct, (int, float))
            else "Rate-card indicative total"
        )

    policy_active_text = (
        "Active" if policy_active is True else ("Inactive" if policy_active is False else "Unknown")
    )
    policy_active_sub = (
        f"{friendly(policy_result.get('policy_type'))} · {policy_result.get('policy_number', '')}"
        if policy_result.get("policy_number")
        else ""
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(kpi_card("Claimed Amount", money_short(claimed_amt), friendly(claim_summary.get("damage_type")) if claim_summary else ""), unsafe_allow_html=True)
    k2.markdown(kpi_card("Indicative Estimate", est_display, est_sub), unsafe_allow_html=True)
    k3.markdown(kpi_card("Coverage Result", friendly(coverage), ", ".join(policy_result.get("rule_ids") or []) or "Rule pending"), unsafe_allow_html=True)
    k4.markdown(kpi_card("Policy on Incident Date", policy_active_text, policy_active_sub), unsafe_allow_html=True)

    # Warnings for system/workflow gaps vs missing claim docs
    system_gaps = report.get("system_gaps") or []
    missing_docs = report.get("missing_documents")
    if missing_docs is None:
        missing_docs = [
            item for item in (report.get("missing_information") or data.get("missing_information") or [])
            if item not in {"authoritative_policy_evidence", "authoritative_sop_evidence", "verified_policy_coverage", "repair_estimate"}
        ]
    if system_gaps:
        st.warning(
            "System/retrieval gaps detected (this usually means the vector index is empty or unavailable): "
            + ", ".join(friendly(x) for x in system_gaps)
        )
    if missing_docs:
        st.warning(
            "Missing claim information / documents: "
            + ", ".join(friendly(x) for x in missing_docs)
        )

    # Policy & Estimate Details (2 columns)
    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown("#### Policy & coverage check")
        if policy_result:
            rule_ids = ", ".join(policy_result.get("rule_ids") or []) or "None"
            excl = ", ".join(friendly(x) for x in (policy_result.get("exclusions_checked") or [])) or "None"
            cancel_str = policy_result.get("cancelled_effective_date") or "Not cancelled"
            st.markdown(
                f'<div class="ns-card">'
                f"<strong>Rule triggered:</strong> <code>{esc(rule_ids)}</code><br>"
                f"<strong>Explanation:</strong> {esc(policy_result.get('explanation') or '—')}<br>"
                f"<strong>Policy type:</strong> {esc(friendly(policy_result.get('policy_type')))}<br>"
                f"<strong>Policy period:</strong> {esc(policy_result.get('effective_date') or '—')} to {esc(policy_result.get('expiry_date') or '—')}<br>"
                f"<strong>Cancellation date:</strong> {esc(cancel_str)}<br>"
                f"<strong>IDV:</strong> {esc(money(policy_result.get('insured_declared_value')))} · "
                f"<strong>Deductible:</strong> {esc(money(policy_result.get('deductible_inr')))}<br>"
                f"<strong>Exclusions checked:</strong> {esc(excl)}"
                f"</div>",
                unsafe_allow_html=True,
            )
        else:
            st.info("Deterministic policy check details are not available for this report.")

    with col_right:
        st.markdown("#### Repair cost breakdown")
        if estimate and estimate.get("ok") is not False:
            basis_label = ESTIMATE_BASIS_LABELS.get(est_basis, friendly(est_basis))
            st.markdown(badge_html(basis_label, "info" if est_basis == "rate_card_repair_estimate" else "warn"), unsafe_allow_html=True)
            if est_basis == "total_loss_valuation_required":
                st.info(
                    "Standard repair rate card does not apply to vehicle theft. "
                    f"Use policy IDV ({money(comparison.get('insured_declared_value'))}) and investigation findings for valuation."
                )
            elif est_basis == "inspection_allowance_only":
                st.info(
                    f"The rate card only records an initial fire inspection allowance ({money(est_total)}). "
                    "Full repair or total-loss valuation requires surveyor inspection."
                )

            items = estimate.get("line_items") or []
            if items:
                df_items = pd.DataFrame([
                    {"Line item": friendly(i.get("item")), "Amount (INR)": money(i.get("amount"))}
                    for i in items if isinstance(i, dict)
                ])
                st.dataframe(df_items, hide_index=True, use_container_width=True)

            e1, e2, e3 = st.columns(3)
            e1.metric("Parts", money_short(estimate.get("parts_total")))
            e2.metric("Labour", money_short(estimate.get("labour_total")))
            e3.metric("Tax", money_short(estimate.get("tax")))

            if estimate.get("severity_multiplier") is not None:
                try:
                    # Fixed sign: 0.75 -> -25% (minor), 1.35 -> +35% (major)
                    adjustment = (float(estimate["severity_multiplier"]) - 1.0) * 100
                    st.caption(
                        f"Severity ({friendly(estimate.get('severity'))}): {adjustment:+.0f}% multiplier applied to parts and labour · "
                        f"Total: **{money(est_total)}**"
                    )
                except (TypeError, ValueError):
                    pass

            if comparison.get("variance_flag") == "high_variance_review_sop_004":
                st.warning(
                    f"Claimed amount ({money(claimed_amt)}) differs from the rate-card estimate ({money(est_total)}) "
                    f"by {comparison.get('difference_pct'):+.1f}% ({money(comparison.get('difference_inr'))}). Flagged for SOP-004 validation."
                )
            if comparison.get("exceeds_idv"):
                st.error(
                    f"Claimed amount ({money(claimed_amt)}) exceeds Insured Declared Value ({money(comparison.get('insured_declared_value'))})."
                )
        else:
            st.info("No repair estimate is available in this assessment.")

    # Specialist Findings (2 columns)
    st.markdown("#### Specialist agent findings")
    s_left, s_right = st.columns(2)
    with s_left:
        st.markdown("**Policy specialist**")
        if isinstance(policy_spec, dict) and policy_spec:
            clauses = policy_spec.get("applicable_clauses") or []
            exclusions = policy_spec.get("exclusions") or []
            conflicts = policy_spec.get("conflicts") or []
            notes = policy_spec.get("notes") or []
            cites = [c.get("chunk_id") for c in (policy_spec.get("citations") or []) if isinstance(c, dict) and c.get("chunk_id")]
            st.markdown(f"**Applicable clauses:** {esc(', '.join(clauses) if clauses else 'None')}")
            st.markdown(f"**Exclusions:** {esc(', '.join(friendly(x) for x in exclusions) if exclusions else 'None')}")
            if conflicts:
                st.markdown(f"**Conflicts flagged:** {esc('; '.join(conflicts))}")
            for n in notes:
                st.caption(f"• {n}")
            if cites:
                st.markdown(
                    '<div class="ns-cite-row">' + "".join(badge_html(cid, "info") for cid in cites) + "</div>",
                    unsafe_allow_html=True,
                )
            if policy_mode == "fallback" and policy_spec.get("fallback_reason"):
                st.caption(f"Fallback reason: `{policy_spec['fallback_reason']}`")
        else:
            st.info("No policy specialist findings.")

    with s_right:
        st.markdown("**Evidence specialist**")
        if isinstance(evidence_spec, dict) and evidence_spec:
            present = evidence_spec.get("present_items") or []
            missing = evidence_spec.get("missing_items") or []
            notes = evidence_spec.get("notes") or []
            cites = [c.get("chunk_id") for c in (evidence_spec.get("citations") or []) if isinstance(c, dict) and c.get("chunk_id")]
            st.markdown(f"**Next step:** {friendly(evidence_spec.get('next_step'))}")
            if present:
                st.markdown(
                    "**Present:** " + " ".join(badge_html(f"✓ {friendly(x)}", "ok") for x in present),
                    unsafe_allow_html=True,
                )
            if missing:
                st.markdown(
                    "**Missing:** " + " ".join(badge_html(f"! {friendly(x)}", "warn") for x in missing),
                    unsafe_allow_html=True,
                )
            for n in notes:
                st.caption(f"• {n}")
            if cites:
                st.markdown(
                    '<div class="ns-cite-row">' + "".join(badge_html(cid, "info") for cid in cites) + "</div>",
                    unsafe_allow_html=True,
                )
            if evidence_mode == "fallback" and evidence_spec.get("fallback_reason"):
                st.caption(f"Fallback reason: `{evidence_spec['fallback_reason']}`")
        else:
            st.info("No evidence specialist findings.")

    # Cited Excerpts
    excerpts = report.get("evidence_excerpts") or []
    if excerpts:
        with st.expander(f"Cited policy & SOP excerpts ({len(excerpts)})", expanded=False):
            for exc_item in excerpts:
                if not isinstance(exc_item, dict):
                    continue
                st.markdown(
                    f'<div class="ns-excerpt">'
                    f'<div class="ns-excerpt-meta">{esc(exc_item.get("chunk_id"))} · '
                    f'{esc(exc_item.get("document_id") or "")} · {esc(friendly(exc_item.get("source_type")))}</div>'
                    f'{esc(exc_item.get("text", ""))}'
                    f"</div>",
                    unsafe_allow_html=True,
                )

    # LangGraph Execution Trace
    trace = data.get("trace") or []
    if show_trace and trace:
        total_ms = sum(float(step.get("duration_ms") or 0) for step in trace if isinstance(step, dict))
        with st.expander(f"Pipeline execution trace ({len(trace)} steps · {total_ms:.0f} ms)", expanded=False):
            df_trace = pd.DataFrame([
                {
                    "Node": friendly(t.get("node")),
                    "Status": friendly(t.get("status")),
                    "Duration (ms)": t.get("duration_ms"),
                    "Result": friendly((t.get("summary") or {}).get("result_status")),
                    "Evidence count": (t.get("summary") or {}).get("evidence_count"),
                }
                for t in trace if isinstance(t, dict)
            ])
            st.dataframe(df_trace, hide_index=True, use_container_width=True)

    with st.expander("Technical response (raw JSON)", expanded=False):
        st.json(data)


# ---------------------------------------------------------------------------
# PAGE 1: Claims Dashboard
# ---------------------------------------------------------------------------
if page == "Claims Dashboard":
    head_l, head_r = st.columns([4, 1])
    with head_l:
        st.subheader("Registered Claims Dashboard")
    with head_r:
        if st.button("Refresh claims", use_container_width=True):
            ensure_claims(force=True)

    claims = ensure_claims()
    if not claims:
        st.info("No claims loaded yet. Ensure the FastAPI server is running and your API key is configured.")
    else:
        total_claims = len(claims)
        active_cnt = sum(1 for c in claims if c.get("claim_status") in {"registered", "under_review", "pending_documents", "pending_review"})
        escalated_cnt = sum(1 for c in claims if c.get("claim_status") == "escalated")
        total_val = sum(float(c.get("estimated_damage_amount") or 0) for c in claims)

        m1, m2, m3, m4 = st.columns(4)
        m1.markdown(kpi_card("Total Claims", str(total_claims), "Seeded synthetic portfolio"), unsafe_allow_html=True)
        m2.markdown(kpi_card("Open / In Progress", str(active_cnt), "Registered, under review or pending"), unsafe_allow_html=True)
        m3.markdown(kpi_card("Escalated", str(escalated_cnt), "Requires priority review"), unsafe_allow_html=True)
        m4.markdown(kpi_card("Total Claimed Value", money_short(total_val), "Cumulative reported amounts"), unsafe_allow_html=True)

        # Filters
        f1, f2, f3, f4 = st.columns([2, 1.5, 1.2, 1.2])
        search = f1.text_input("Search", placeholder="Claim ID, policy, or description…").strip().lower()
        all_statuses = sorted({c.get("claim_status", "") for c in claims if c.get("claim_status")})
        status_filter = f2.multiselect("Status", options=all_statuses, format_func=friendly)
        all_damage = ["All"] + sorted({c.get("damage_type", "") for c in claims if c.get("damage_type")})
        damage_filter = f3.selectbox("Damage type", options=all_damage, format_func=lambda v: "All" if v == "All" else friendly(v))
        all_pol_types = ["All"] + sorted({c.get("policy_type", "") for c in claims if c.get("policy_type")})
        pol_filter = f4.selectbox("Policy type", options=all_pol_types, format_func=lambda v: "All" if v == "All" else friendly(v))

        filtered = []
        for c in claims:
            if search and search not in f"{c.get('claim_id','')} {c.get('policy_number','')} {c.get('reported_description','')}".lower():
                continue
            if status_filter and c.get("claim_status") not in status_filter:
                continue
            if damage_filter != "All" and c.get("damage_type") != damage_filter:
                continue
            if pol_filter != "All" and c.get("policy_type") != pol_filter:
                continue
            filtered.append(c)

        if filtered:
            df = pd.DataFrame([
                {
                    "Claim ID": c.get("claim_id"),
                    "Policy": c.get("policy_number"),
                    "Policy Type": friendly(c.get("policy_type")),
                    "Policy Status": friendly(c.get("policy_status")),
                    "Incident Date": c.get("incident_date"),
                    "Vehicle": friendly(c.get("vehicle_type")),
                    "Damage": friendly(c.get("damage_type")),
                    "Severity": friendly(c.get("severity")),
                    "Claimed (INR)": money_short(c.get("estimated_damage_amount")),
                    "Status": friendly(c.get("claim_status")),
                    "Missing Docs": len(c.get("evidence_missing") or []),
                }
                for c in filtered
            ])
            st.dataframe(df, hide_index=True, use_container_width=True)

            st.markdown("#### Quick claim inspector")
            selected_id = select_claim_widget(filtered, "dashboard_claim_select", "Inspect claim")
            selected = next((c for c in filtered if c["claim_id"] == selected_id), None)
            if selected:
                present = selected.get("evidence_present") or []
                missing = selected.get("evidence_missing") or []
                present_html = " ".join(badge_html(f"✓ {friendly(x)}", "ok") for x in present) or badge_html("None listed", "muted")
                missing_html = " ".join(badge_html(f"! {friendly(x)}", "warn") for x in missing) or badge_html("None missing", "ok")
                st.markdown(
                    f'<div class="ns-card">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">'
                    f'<div class="ns-card-title" style="margin:0;">{esc(selected["claim_id"])} · {esc(friendly(selected.get("damage_type")))}</div>'
                    f'{badge_html(friendly(selected.get("claim_status")), status_variant(selected.get("claim_status")))}'
                    f"</div>"
                    f'<p style="margin:0.4rem 0;color:#334155;">{esc(selected.get("reported_description", ""))}</p>'
                    f'<div style="font-size:0.86rem;color:#475569;margin-bottom:0.45rem;">'
                    f'<strong>Policy:</strong> {esc(selected.get("policy_number"))} ({esc(friendly(selected.get("policy_type")))}, {esc(friendly(selected.get("policy_status")))}) · '
                    f'<strong>IDV:</strong> {esc(money_short(selected.get("insured_declared_value")))} · '
                    f'<strong>Deductible:</strong> {esc(money_short(selected.get("deductible_inr")))} · '
                    f'<strong>Assigned team:</strong> {esc(friendly(selected.get("assigned_team")))}'
                    f"</div>"
                    f'<div style="font-size:0.82rem;"><strong>Evidence present:</strong> {present_html}</div>'
                    f'<div style="font-size:0.82rem;margin-top:0.35rem;"><strong>Evidence missing:</strong> {missing_html}</div>'
                    f"</div>",
                    unsafe_allow_html=True,
                )
                a1, a2, _ = st.columns([1.4, 1.4, 3])
                if role == "Claims Officer":
                    if a1.button("Assess this claim →", type="primary", use_container_width=True):
                        navigate_to("Preliminary Assessment", selected_id)
                else:
                    if a1.button("Open review queue →", type="primary", use_container_width=True):
                        navigate_to("Human Review", selected_id)
                if a2.button("View audit timeline", use_container_width=True):
                    navigate_to("Audit Timeline", selected_id)
        else:
            st.info("No claims match the selected filters.")


# ---------------------------------------------------------------------------
# PAGE 2: Preliminary Assessment (Officer)
# ---------------------------------------------------------------------------
elif page == "Preliminary Assessment":
    st.subheader("Preliminary Claim Assessment")
    st.caption(
        "Runs deterministic policy & rate-card tools, retrieves role-authorized Policy/SOP passages, "
        "and invokes the Policy & Evidence specialist agents."
    )

    claims = ensure_claims()
    sel_col, btn_col1, btn_col2 = st.columns([3, 1.3, 1.3])
    with sel_col:
        claim_id = select_claim_widget(claims, "assess_claim_select", "Select claim to assess")

    # Never display or submit an assessment belonging to a different claim
    current_assessment = st.session_state.get("assessment")
    if current_assessment and current_assessment.get("claim_id") != claim_id:
        st.session_state.pop("assessment", None)
        current_assessment = None

    with btn_col1:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        run_clicked = st.button(
            "Run assessment",
            type="primary",
            disabled=not claim_id or role != "Claims Officer",
            use_container_width=True,
        )
    with btn_col2:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        submit_clicked = st.button(
            "Submit for review",
            disabled=not claim_id or role != "Claims Officer",
            use_container_width=True,
            help="Submits the assessment to the Human Review queue. Reuses the latest run when available.",
        )

    if run_clicked and claim_id:
        with st.spinner(f"Running preliminary assessment for {claim_id}…"):
            result = api("POST", f"/claims/{claim_id}/preliminary-assessment")
            if result is not None:
                st.session_state["assessment"] = result
                current_assessment = result

    if submit_clicked and claim_id:
        payload = {}
        if current_assessment and current_assessment.get("execution_id"):
            payload["execution_id"] = current_assessment["execution_id"]
        with st.spinner(f"Submitting {claim_id} for human review…"):
            result = api("POST", f"/claims/{claim_id}/submit-for-review", body=payload)
            if result:
                st.success(f"Submitted for human review · Review ID: `{result['review_id']}`")
                st.session_state["last_review"] = result["review_id"]
                if not current_assessment and isinstance(result.get("report"), dict):
                    st.session_state["assessment"] = result["report"]
                    current_assessment = result["report"]

    if current_assessment:
        assessment_view(current_assessment)
    elif claim_id:
        st.info("Click **Run assessment** to evaluate policy coverage, indicative repair costs, and specialist findings.")


# ---------------------------------------------------------------------------
# PAGE 3: Knowledge Assistant (RAG)
# ---------------------------------------------------------------------------
elif page == "Knowledge Assistant":
    top_l, top_r = st.columns([4, 1])
    with top_l:
        st.subheader("Policy & SOP Knowledge Assistant")
        st.caption(
            f"Grounded hybrid RAG (Dense + BM25 + RRF) scoped to **{meta['access']}**."
        )
    with top_r:
        if st.button("New session", use_container_width=True):
            result = api("POST", "/knowledge/session")
            if result:
                st.session_state["session_id"] = result["session_id"]
                st.session_state["chat"] = []
                st.rerun()

    # Auto-create session on first visit when API key is configured
    if key and not st.session_state.get("session_id"):
        created = api("POST", "/knowledge/session", silent=True)
        if created:
            st.session_state["session_id"] = created["session_id"]
            st.session_state.setdefault("chat", [])

    with st.expander("Retrieval filters", expanded=False):
        rf1, rf2 = st.columns([3, 1])
        allowed_sources = (
            ["policy", "sop", "historical_claim"]
            if role == "Claims Reviewer"
            else ["policy", "sop"]
        )
        selected_sources = rf1.multiselect(
            "Source types",
            options=allowed_sources,
            format_func=friendly,
            help=(
                "Historical claim summaries are only accessible to Claims Reviewers."
                if role == "Claims Officer"
                else "Leave empty to search all authorized sources."
            ),
        )
        top_k = rf2.slider("Max sources (top_k)", min_value=3, max_value=15, value=8)

    # Starter prompts when chat is empty
    pending_prompt = None
    if not st.session_state.get("chat"):
        st.markdown("**Try a question:**")
        starters = [
            "What documents are required when registering a new motor claim?",
            "Does third-party-only cover own-vehicle accidental damage?",
            "When should a claim be escalated for fraud indicators?",
        ]
        if role == "Claims Reviewer":
            starters.append("Summarize historical theft claim HIST-004.")
        cols = st.columns(len(starters))
        for col, text in zip(cols, starters):
            if col.button(text, use_container_width=True):
                pending_prompt = text

    for entry in st.session_state.get("chat", []):
        with st.chat_message(entry["role"]):
            if entry["role"] == "assistant":
                if entry.get("generation_unavailable"):
                    st.warning("Answer generation was unavailable; showing retrieved authorized sources for manual review.")
                elif entry.get("abstained"):
                    st.info("Insufficient evidence in authorized documents to provide a grounded answer.")
                st.write(entry["text"])
                citations = entry.get("citations") or []
                if citations:
                    st.markdown(
                        '<div class="ns-cite-row">'
                        + "".join(
                            badge_html(
                                f"{c.get('chunk_id')} (p.{c.get('page', '?')})",
                                "info",
                            )
                            for c in citations if isinstance(c, dict) and c.get("chunk_id")
                        )
                        + "</div>",
                        unsafe_allow_html=True,
                    )
                chunks = entry.get("retrieved_chunks") or []
                rewritten = entry.get("rewritten_query")
                if chunks or rewritten:
                    with st.expander(f"Source excerpts ({len(chunks)})", expanded=False):
                        if rewritten and rewritten != entry.get("original_question"):
                            st.caption(f"Contextualized query: *{rewritten}*")
                        for ch in chunks:
                            if not isinstance(ch, dict):
                                continue
                            st.markdown(
                                f'<div class="ns-excerpt">'
                                f'<div class="ns-excerpt-meta">{esc(ch.get("chunk_id"))} · '
                                f'{esc(ch.get("document_id") or "")} · {esc(friendly(ch.get("source_type")))} · '
                                f'Page {esc(ch.get("page", "?"))}</div>'
                                f'{esc(str(ch.get("text", ""))[:600])}'
                                f"</div>",
                                unsafe_allow_html=True,
                            )
            else:
                st.write(entry["text"])

    typed_question = st.chat_input(
        "Ask about a policy, SOP, or coverage rule…",
        disabled=not st.session_state.get("session_id"),
    )
    question = pending_prompt or typed_question
    if question and st.session_state.get("session_id"):
        body = {"question": question, "top_k": top_k}
        if selected_sources:
            body["source_types"] = selected_sources
        with st.spinner("Searching authorized documents…"):
            answer = api(
                "POST",
                "/knowledge/query",
                body=body,
                params={"session_id": st.session_state["session_id"]},
            )
        if answer is not None:
            st.session_state.setdefault("chat", []).extend([
                {"role": "user", "text": question},
                {
                    "role": "assistant",
                    "text": str(answer.get("answer", answer)),
                    "citations": answer.get("citations") or [],
                    "retrieved_chunks": answer.get("retrieved_chunks") or [],
                    "abstained": bool(answer.get("abstained")),
                    "generation_unavailable": bool(answer.get("generation_unavailable")),
                    "rewritten_query": answer.get("rewritten_query"),
                    "original_question": question,
                },
            ])
            st.rerun()
    elif not st.session_state.get("session_id"):
        st.info("Could not start a knowledge session yet. Verify the API is online and click **New session**.")


# ---------------------------------------------------------------------------
# PAGE 4: Human Review (Reviewer)
# ---------------------------------------------------------------------------
elif page == "Human Review":
    st.subheader("Human Review Queue")
    if role != "Claims Reviewer":
        st.warning("Human Review access is restricted to Claims Reviewers.")
    else:
        r_f1, r_f2 = st.columns([3, 1])
        review_status_filter = r_f1.selectbox(
            "Filter by review status",
            options=[
                "pending_review",
                "approved_for_progression",
                "overridden",
                "open_awaiting_information",
                "all",
            ],
            format_func=lambda v: "All Reviews" if v == "all" else friendly(v),
        )
        with r_f2:
            st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
            force_refresh = st.button("Refresh queue", use_container_width=True)

        if force_refresh or st.session_state.get("reviews_status_loaded") != review_status_filter:
            res = api("GET", "/reviews", params={"status": review_status_filter})
            if res is not None:
                st.session_state["reviews_cache"] = res.get("reviews", [])
                st.session_state["reviews_status_loaded"] = review_status_filter

        reviews = st.session_state.get("reviews_cache", [])
        if not reviews:
            st.info(f"No reviews found for status **{friendly(review_status_filter)}**.")
        else:
            def _review_label(r: dict) -> str:
                rep = r.get("preliminary_report") or {}
                cs = rep.get("claim_summary") or {}
                dmg = friendly(cs.get("damage_type")) if cs.get("damage_type") else "Claim"
                return (
                    f"{r.get('claim_id')} · {dmg} · {friendly(r.get('status'))} · "
                    f"{format_timestamp(r.get('created_at'))}"
                )

            review_ids = [r["review_id"] for r in reviews]
            by_rid = {r["review_id"]: r for r in reviews}
            selected_rid = st.selectbox(
                "Select review case",
                options=review_ids,
                format_func=lambda rid: _review_label(by_rid[rid]),
            )
            selected = by_rid[selected_rid]

            st.markdown(
                f'<div class="ns-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">'
                f'<div><strong>Review ID:</strong> <code>{esc(selected["review_id"])}</code> · '
                f'<strong>Submitted by:</strong> <code>{esc(selected.get("officer_id") or "—")}</code> · '
                f'<strong>At:</strong> {esc(format_timestamp(selected.get("created_at")))}</div>'
                f'{badge_html(friendly(selected.get("status")), status_variant(selected.get("status")))}'
                f"</div></div>",
                unsafe_allow_html=True,
            )

            report = selected.get("preliminary_report")
            if isinstance(report, dict):
                assessment_view(report)
            else:
                st.info("No serialized preliminary report was stored for this review.")
                with st.expander("Stored evidence references"):
                    st.write(display_value(selected.get("evidence", [])))

            st.divider()
            if selected.get("status") == "pending_review":
                st.markdown("#### Record human decision")
                default_missing = "\n".join(
                    (report.get("missing_documents") or []) if isinstance(report, dict) else []
                )
                decision = st.selectbox(
                    "Decision",
                    options=["approve", "override", "request_more_information"],
                    format_func=friendly,
                )
                reason = ""
                replacement = OVERRIDE_RECOMMENDATIONS[0]
                missing_text = ""
                if decision == "override":
                    replacement = st.selectbox(
                        "Replacement recommendation",
                        options=OVERRIDE_RECOMMENDATIONS,
                        format_func=friendly,
                    )
                    reason = st.text_area(
                        "Override justification (required)",
                        placeholder="Explain the policy clause, exclusion, or factual basis for overriding the AI recommendation.",
                    )
                elif decision == "request_more_information":
                    missing_text = st.text_area(
                        "Missing items (one per line, required)",
                        value=default_missing,
                        placeholder="e.g.\nclose_up_damage_photos\npolice_report",
                    )

                if st.button("Record decision", type="primary"):
                    body: dict = {"decision": decision}
                    if decision == "override":
                        body.update(reason=reason, new_recommendation=replacement)
                    elif decision == "request_more_information":
                        body["missing_items"] = [x.strip() for x in missing_text.splitlines() if x.strip()]
                    result = api("POST", f"/reviews/{selected_rid}/decision", body=body)
                    if result:
                        st.success(
                            f"Decision recorded: {friendly(result['decision'])} → **{friendly(result['status'])}**"
                        )
                        st.session_state.pop("reviews_status_loaded", None)
                        st.session_state.pop("audit_claim_loaded", None)
                        st.rerun()
            else:
                st.markdown("#### Recorded reviewer decision")
                st.markdown(
                    f'<div class="ns-card">'
                    f'<strong>Decision:</strong> {badge_html(friendly(selected.get("human_decision")), status_variant(selected.get("human_decision")))}<br>'
                    f'<strong>Reviewer:</strong> <code>{esc(selected.get("reviewer_id") or "—")}</code> · '
                    f'<strong>Updated:</strong> {esc(format_timestamp(selected.get("updated_at")))}<br>'
                    f'<strong>Recommendation:</strong> {esc(friendly(selected.get("original_recommendation")))} → '
                    f'<strong>{esc(friendly(selected.get("final_recommendation")))}</strong><br>'
                    f'<strong>Reason:</strong> {esc(selected.get("reason") or "—")}<br>'
                    f'<strong>Missing items:</strong> {esc(display_value(selected.get("missing_items")))}'
                    f"</div>",
                    unsafe_allow_html=True,
                )


# ---------------------------------------------------------------------------
# PAGE 5: Audit Timeline
# ---------------------------------------------------------------------------
elif page == "Audit Timeline":
    st.subheader("Case Audit Timeline")
    claims = ensure_claims()
    a_col1, a_col2 = st.columns([3.5, 1])
    with a_col1:
        case_id = select_claim_widget(claims, "audit_claim_select", "Select claim case")
    with a_col2:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        refresh_audit = st.button("Refresh audit", use_container_width=True)

    if case_id and (refresh_audit or st.session_state.get("audit_claim_loaded") != case_id):
        res = api("GET", f"/cases/{case_id}/audit")
        if res is not None:
            st.session_state["audit_events"] = res.get("events", [])
            st.session_state["audit_claim_loaded"] = case_id

    events = st.session_state.get("audit_events", [])
    if events:
        groups: dict[str, list[dict]] = {}
        for event in events:
            groups.setdefault(event["review_id"], []).append(event)
        st.caption(
            f"**{len(groups)}** review cycle(s) · **{len(events)}** durable audit event(s) for `{case_id}`"
        )
        for review_id, history in groups.items():
            latest_status = history[-1].get("new_status")
            with st.expander(f"Review {review_id[:8]}… · {friendly(latest_status)} ({len(history)} events)", expanded=True):
                st.caption(f"Full Review ID: `{review_id}`")
                for ev in history:
                    dec = ev.get("decision")
                    old_st = friendly(ev.get("old_status")) if ev.get("old_status") else "New"
                    new_st = friendly(ev.get("new_status"))
                    reason_html = (
                        f'<div style="margin-top:0.25rem;color:#334155;font-size:0.86rem;"><strong>Reason:</strong> {esc(ev["reason"])}</div>'
                        if ev.get("reason")
                        else ""
                    )
                    st.markdown(
                        f'<div class="ns-timeline-item">'
                        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">'
                        f'<div>{badge_html(friendly(dec), status_variant(dec))} '
                        f'<strong>{esc(old_st)}</strong> → <strong>{esc(new_st)}</strong></div>'
                        f'<div style="font-size:0.78rem;color:#64748B;">{esc(format_timestamp(ev.get("timestamp")))} · <code>{esc(ev.get("actor_id"))}</code></div>'
                        f"</div>"
                        f"{reason_html}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
    else:
        st.info(f"No audit events recorded yet for `{case_id or 'this claim'}`.")
