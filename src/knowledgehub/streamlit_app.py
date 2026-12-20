"""KnowledgeHub interface: python -m streamlit run streamlit_app.py"""
import os
import requests
import streamlit as st
from pathlib import Path
from dotenv import load_dotenv

# Locate the project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load environment variables from the project root
load_dotenv(PROJECT_ROOT / ".env")

st.set_page_config(page_title='Northstar KnowledgeHub', layout='wide', page_icon='🚗')
st.title('Northstar Assurance | KnowledgeHub')
st.caption('Training environment · Preliminary recommendations require human review; never settlement approval.')
base = st.sidebar.text_input('API URL', os.getenv('KNOWLEDGEHUB_API_URL', 'http://127.0.0.1:8000')).rstrip('/')
role = st.sidebar.radio('Role', ['Claims Officer', 'Claims Reviewer'])
key = os.getenv('OFFICER_API_KEY' if role == 'Claims Officer' else 'REVIEWER_API_KEY', '')
if not key:
    st.error('Missing role API key in .env. Configure OFFICER_API_KEY and REVIEWER_API_KEY, then restart Streamlit.')
identity = (role, key)
if st.session_state.get('_identity') != identity:
    for name in ('session_id', 'chat', 'pending', 'assessment', 'audit_events', 'claims', 'last_review', 'selected_claim'):
        st.session_state.pop(name, None)
    st.session_state['_identity'] = identity

def api(method, path, body=None, params=None):
    if not key:
        st.warning('Role API key is not configured in the environment.')
        return None
    try:
        response = requests.request(method, base + path, json=body, params=params,
                                    headers={'X-API-Key': key}, timeout=120)
        data = response.json()
        if not response.ok:
            st.error(f'{response.status_code}: {data.get("detail", data)}')
            return None
        return data
    except (requests.RequestException, ValueError) as exc:
        st.error(f'API unavailable or invalid response: {exc}')
        return None

def display_value(value):
    if value is None or value == '' or value == [] or value == {}:
        return 'Not available'
    if isinstance(value, (list, tuple)):
        return ', '.join(map(str, value)) or 'Not available'
    if isinstance(value, dict):
        return ', '.join(f'{k}: {display_value(v)}' for k, v in value.items())
    return str(value)


def friendly(value):
    text = display_value(value)
    return text.replace('_', ' ').strip().title() if text != 'Not available' else text


def money(value):
    try:
        return f"₹{float(value):,.2f}"
    except (ValueError, TypeError):
        return 'Not available'


def assessment_view(data):
    report = data.get('preliminary_report') or data
    if not isinstance(report, dict):
        st.warning('Assessment details are unavailable.')
        with st.expander('Technical response'):
            st.json(data)
        return
    estimate = report.get('estimate') or data.get('estimate') or {}
    if not isinstance(estimate, dict):
        estimate = {}
    recommendation = report.get('recommendation') or report.get('status') or data.get('status')
    coverage = report.get('coverage_result') or data.get('coverage_result')
    st.subheader('Claim assessment overview')
    c1, c2, c3 = st.columns(3)
    c1.metric('Indicative repair cost', money(estimate.get('total')))
    c2.metric('AI recommendation', friendly(recommendation))
    c3.metric('Coverage', friendly(coverage))
    st.caption('Claim: ' + display_value(report.get('claim_id') or data.get('claim_id')))
    st.info('Preliminary assessment only. Human review is required; this is not an approved payout.')
    summary = report.get('summary') or data.get('summary')
    if summary:
        st.markdown('**Assessment summary**')
        st.write(display_value(summary))

    st.divider()
    st.subheader('Repair cost breakdown')
    if estimate:
        items = estimate.get('line_items') or []
        if isinstance(items, list) and items:
            for item in items:
                if isinstance(item, dict):
                    st.write(f"{friendly(item.get('item'))}: **{money(item.get('amount'))}**")
        c1, c2, c3 = st.columns(3)
        c1.metric('Parts', money(estimate.get('parts_total')))
        c2.metric('Labour', money(estimate.get('labour_total')))
        c3.metric('Tax', money(estimate.get('tax')))
        if estimate.get('severity_multiplier') is not None:
            try:
                adjustment = (1 - float(estimate['severity_multiplier'])) * 100
                st.caption(f'Severity adjustment: {adjustment:+.0f}% applied to parts and labour.')
            except (TypeError, ValueError):
                pass
        st.markdown(f"### Total estimated cost: {money(estimate.get('total'))}")
        st.caption('Indicative estimate based on the configured rate card; not a repair authorization or settlement.')
    else:
        st.info('No repair estimate is available in this assessment.')

    st.divider()
    st.subheader('AI assessment and next steps')
    missing = report.get('missing_information') or data.get('missing_information') or []
    if missing:
        st.warning('Additional information needed: ' + friendly(missing) if isinstance(missing, str) else 'Additional information is needed before final review.')
        if isinstance(missing, (list, tuple)):
            for item in missing:
                st.write('• ' + friendly(item))
    specialist = report.get('specialist_findings') or data.get('specialist_findings') or {}
    if not isinstance(specialist, dict):
        specialist = {}
    policy = specialist.get('policy') or {}
    evidence = specialist.get('evidence') or {}
    left, right = st.columns(2)
    with left:
        st.markdown('#### Policy assessment')
        if isinstance(policy, dict):
            st.write(display_value(policy.get('summary') or policy.get('applicable_clauses')))
            if policy.get('exclusions'):
                with st.expander('Relevant exclusions'):
                    st.write(display_value(policy['exclusions']))
        else:
            st.write(display_value(policy))
    with right:
        st.markdown('#### Evidence assessment')
        if isinstance(evidence, dict):
            st.write('Next step: ' + friendly(evidence.get('next_step')))
            if evidence.get('missing_items') and not missing:
                st.write('Missing: ' + display_value(evidence['missing_items']))
        else:
            st.write(display_value(evidence))
    with st.expander('Supporting evidence and technical details'):
        st.write('Policy references:', display_value(report.get('citations') or data.get('citations')))
        st.json(data)

if role == 'Claims Officer':
    knowledge, claims, assessment, audit = st.tabs(['Knowledge Assistant', 'Claims Dashboard', 'Assessment', 'Audit Timeline'])
else:
    knowledge, claims, assessment, reviews, audit = st.tabs(['Knowledge Assistant', 'Claims Dashboard', 'Assessment', 'Human Review', 'Audit Timeline'])
with knowledge:
    st.subheader('Knowledge assistant')
    if st.button('New session'):
        result = api('POST', '/knowledge/session')
        if result:
            st.session_state['session_id'] = result['session_id']
            st.session_state['chat'] = []
    for entry in st.session_state.get('chat', []):
        with st.chat_message(entry['role']):
            st.write(entry['text'])
    question = st.chat_input('Ask about a policy or SOP', disabled=not st.session_state.get('session_id'))
    if question:
        answer = api('POST', '/knowledge/query', {'question': question}, {'session_id': st.session_state['session_id']})
        if answer is not None:
            st.session_state.setdefault('chat', []).extend([{'role':'user','text':question}, {'role':'assistant','text':str(answer.get('answer', answer))}])
            st.rerun()
    if not st.session_state.get('session_id'):
        st.info('Start a session first.')
with claims:
    st.subheader('Registered claims')
    if st.button('Refresh claims'):
        result = api('GET', '/claims')
        if result is not None:
            st.session_state['claims'] = result['claims']
    registered = st.session_state.get('claims', [])
    if registered:
        st.dataframe(registered, use_container_width=True, hide_index=True)
        st.caption('Copy any existing claim ID for assessment.')
if assessment is not None:
    with assessment:
        claim_id = st.text_input('Claim ID', value=st.session_state.get('selected_claim','CLM-1001'), key='assess_id').strip()
        if st.button('Run preliminary assessment', disabled=not claim_id or role != 'Claims Officer'):
            result = api('POST', f'/claims/{claim_id}/preliminary-assessment')
            if result is not None:
                st.session_state['assessment'] = result
        if st.session_state.get('assessment'):
            assessment_view(st.session_state['assessment'])
        if role == 'Claims Officer' and st.button('Submit for human review', disabled=not claim_id):
            result = api('POST', f'/claims/{claim_id}/submit-for-review')
            if result:
                st.success(f"Review created: {result['review_id']}")
                st.session_state['last_review'] = result['review_id']
if role == 'Claims Reviewer':
    with reviews:
        st.subheader('Human review')
        if role != 'Claims Reviewer':
            st.info('Reviewer access only.')
        else:
            if st.button('Refresh pending reviews'):
                result = api('GET', '/reviews', params={'status':'pending_review'})
                if result is not None:
                    st.session_state['pending'] = result.get('reviews', [])
            pending = st.session_state.get('pending', [])
            selected = None
            if pending:
                choices = {f"{r.get('claim_id', 'Claim')} | Awaiting review ({i + 1})": r for i, r in enumerate(pending)}
                selected = choices[st.selectbox('Select pending claim', list(choices))]
                st.markdown('#### Review summary')
                st.write('Claim:', selected.get('claim_id', 'Not available'))
                st.write('AI recommendation:', friendly(selected.get('original_recommendation')))
                if isinstance(selected.get('preliminary_report'), dict):
                    assessment_view(selected['preliminary_report'])
                elif isinstance(selected.get('assessment'), dict):
                    assessment_view(selected['assessment'])
                else:
                    with st.expander('Evidence references'):
                        st.write(display_value(selected.get('evidence', [])))
                    st.caption('Full assessment details are not included in the pending-review response.')
            else:
                st.info('No pending reviews loaded. Select Refresh pending reviews.')
            review_id = selected.get('review_id') if selected else None
            decision = st.selectbox('Decision', ['approve','override','request_more_information'])
            reason = st.text_area('Override reason') if decision == 'override' else ''
            recommendation = st.text_input('Replacement recommendation') if decision == 'override' else ''
            missing = st.text_area('Missing items (one per line)') if decision == 'request_more_information' else ''
            if st.button('Record decision', disabled=not review_id):
                body = {'decision':decision}
                if decision == 'override':
                    body.update(reason=reason, new_recommendation=recommendation)
                if decision == 'request_more_information':
                    body['missing_items'] = [x.strip() for x in missing.splitlines() if x.strip()]
                result = api('POST', f'/reviews/{review_id}/decision', body)
                if result:
                    st.success('Review decision recorded')
                    st.write('Original:', result['original_recommendation'])
                    st.write('Decision:', result['decision'])
                    st.write('Case status:', result['status'])
                    st.session_state.pop('pending', None)
with audit:
    st.subheader('Case audit timeline')
    case = st.text_input('Case ID', value=st.session_state.get('selected_claim','CLM-1001')).strip()
    if st.button('Load audit history', disabled=not case):
        result = api('GET', f'/cases/{case}/audit')
        if result is not None:
            st.session_state['audit_events'] = result.get('events', [])
    events = st.session_state.get('audit_events', [])
    if events:
        groups = {}
        for event in events:
            groups.setdefault(event['review_id'], []).append(event)
        st.caption(f'{len(groups)} review(s) · {len(events)} audit event(s). Each review usually has a submission and a decision.')
        for review_id, history in groups.items():
            with st.expander(f"Review {review_id} · {history[-1]['new_status']}", expanded=True):
                for event in history:
                    st.markdown(f"**{event['decision']}**: {event.get('old_status') or 'New'} → {event['new_status']}")
                    st.caption(f"{event['timestamp']} · {event['actor_id']}")
                    if event.get('reason'):
                        st.write('Reason:', event['reason'])
    else:
        st.info('Load a case to view its review history.')
