"""USDA engagement analytics prototype — aggregated data, not verified individual users.
Run: streamlit run app.py. Working analysis only; not final validated release.
"""
from pathlib import Path
import json, os
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
st.set_page_config(page_title='USDA | Digital Service Insights',layout='wide',page_icon='🌾')
st.markdown('''<style>.block-container{padding-top:1.4rem;max-width:1350px}.subtle{color:#596772;font-size:0.92rem}.small-note{font-size:.88rem;color:#596772}</style>''',unsafe_allow_html=True)

@st.cache_data
def load():
    files=['page_summary','bot_sensitivity_by_page','predictor_importance','model_validation_by_page','profile_candidates','page_device_records','flagged_grouped_records','screening_thresholds','data_audit_summary']
    return {n:pd.read_csv(DATA/(n+'.csv')) for n in files}
D=load()
summary=D['page_summary'];bot=D['bot_sensitivity_by_page'];importance=D['predictor_importance'];profiles=D['profile_candidates'];validation=D['model_validation_by_page']
PAGES=['Homepage','Radio','Press releases','Product of USA','Grants and loans','Veterans']

st.title('USDA Digital Service Insights')
st.caption('Working executive analytics prototype • Six USDA.gov page types • Website session groups (not unique visitors)')
st.warning('**Methodology status:** Bot flags are suspicion indicators, not confirmed bots. Engagement is not directly observed task completion. Radio detail rows do not reconcile with the export summary; summary and detailed analyses are shown separately.',icon='⚠️')

st.sidebar.header('Analysis controls')
selection=st.sidebar.multiselect('Pages',PAGES,default=PAGES)
if not selection:
    st.info('Select at least one page in the sidebar.');st.stop()
scenarios=['High-suspicion rows excluded','All extracted detailed records']
scenario=st.sidebar.radio('Model scenario',scenarios,index=0)
st.sidebar.caption('Screening changes which grouped records are included. It does not identify verified human visitors.')

rec_map={
('Radio','desktop'):('Traffic quality / low engagement','Audit desktop traffic sources and automated access; test whether radio content and playback entry paths are discoverable after screening.','High','Traffic contamination makes observed patterns difficult to interpret.'),
('Radio','mobile'):('Low-engagement audio discovery','Test audio-player accessibility, mobile landing-page clarity, and alternative transcript links.','High','Observed low engagement; content friction has not been established.'),
('Press releases','desktop'):('News-to-service handoff','Test clear links from articles to relevant program pages and related resources.','Medium','Engagement is lower than some other page/device groups.'),
('Product of USA','mobile'):('Mobile information discovery','Test concise explanations and clear next-step links on smaller screens.','Medium','Small grouped holdout; interpretation is tentative.'),
('Grants and loans','mobile'):('Program navigation','Test eligibility checklists and step-by-step application pathways; preserve effective existing navigation.','Medium','Relatively strong engagement does not establish task completion.'),
('Homepage','desktop'):('Homepage discovery','Use task-based usability tests to evaluate navigation, search results, and entry pathways.','Medium','Engagement varies by page and device; no direct observed task failures.'),
('Veterans','desktop'):('Small-sample specialized support','Interview veteran visitors and test direct links to veteran-focused services before changing content.','Exploratory','Only a small held-out sample of sessions.'),
}

def recommendation(page,device):
    if (page,device) in rec_map:return rec_map[(page,device)]
    if page=='Veterans':return ('Specialized service access','Test clear program categories and one-step access to veteran resources.','Exploratory','Low sample size limits confidence.')
    if page=='Grants and loans':return ('Application support','Evaluate eligibility explanations, resource filters, and guided navigation.','Medium','Engagement cannot establish completed applications.')
    return ('Content discovery','Test task-based navigation, related links, and mobile readability for this audience.','Exploratory','Segment characteristics are not direct usability evidence.')

page_summary=summary[summary.page.isin(selection)&summary.page.isin(PAGES)].copy()
strict=bot[bot.page.isin(selection)].copy()
seg=profiles[(profiles.scenario==scenario)&(profiles.page.isin(selection))].copy()
if len(seg):
    seg['segment']=seg.page+' / '+seg.device
    seg['service_focus']=[recommendation(r.page,r.device)[0] for r in seg.itertuples()]
    seg['suggested_action']=[recommendation(r.page,r.device)[1] for r in seg.itertuples()]
    seg['priority']=[recommendation(r.page,r.device)[2] for r in seg.itertuples()]

sections=st.tabs(['Executive overview','Exploratory deep dive','Traffic quality','Predictive drivers','Profiles & friction','Strategic AI assistant','Methods & limitations'])
with sections[0]:
    st.subheader('Page-level descriptive overview')
    st.info('**Who is represented?** These figures measure **website sessions (visits)**, not the number of **unique visitors (people)**. One visitor can generate multiple sessions. The current exported data cannot reliably show whether a particular visitor found what they needed or returned to the same content.')
    c1,c2,c3=st.columns(3)
    c1.metric('Sessions • export summaries',f"{page_summary.total_sessions.sum():,.0f}")
    c2.metric('Engagement • export summaries',f"{100*sum(page_summary.total_sessions*page_summary.engagement_rate_pct/100)/sum(page_summary.total_sessions):.1f}%")
    c3.metric('Pages in view',len(page_summary))
    st.caption('The exported page summaries have different reconciliation quality. These figures should not be merged with record-level modeling results.')
    fig=px.bar(page_summary.sort_values('engagement_rate_pct'),x='engagement_rate_pct',y='page',orientation='h',text='engagement_rate_pct',labels={'page':'','engagement_rate_pct':'Engagement rate (%)'},title='Engagement rate by webpage — original export summaries')
    fig.update_traces(texttemplate='%{text:.1f}%',textposition='outside');fig.update_layout(xaxis_range=[0,100],height=370,margin=dict(l=10,r=20,t=60,b=20))
    st.plotly_chart(fig,use_container_width=True)
    st.subheader('Device distribution')
    for field,label in [('desktop_sessions','Desktop'),('mobile_sessions','Mobile'),('tablet_sessions','Tablet')]:
        page_summary[label]=page_summary[field]/page_summary.total_sessions*100
    mix=page_summary.melt(id_vars='page',value_vars=['Desktop','Mobile','Tablet'],var_name='Device',value_name='Share (%)')
    fig=px.bar(mix,x='page',y='Share (%)',color='Device',barmode='stack',title='Session share by device — page export summaries')
    fig.update_layout(height=350);st.plotly_chart(fig,use_container_width=True)
    st.divider()
    st.subheader('System-wide USDA comparison')
    st.info('The six-page workbook is not a system-wide USDA agency dataset. An official dated GSA USDA export is still required for a fully reproducible system-wide view. This page links to the authoritative live dashboard rather than inserting unverified current totals.')
    st.link_button('Open official GSA USDA dashboard','https://analytics.usa.gov/agriculture/')


with sections[1]:
    st.subheader('Exploratory evidence — detailed source records')
    st.caption('Detailed rows are a separate extraction from the summary totals. Dates contain month/day only; the calendar year cannot be recovered consistently. All comparisons below use detailed rows alone.')
    detail=D['page_device_records'].copy()
    detail=detail[detail.page.isin(selection)&detail.page.isin(PAGES)]
    detail=detail[(detail.sessions>0)&detail.engaged_sessions.notna()]
    countries=detail.groupby('country',dropna=False).agg(sessions=('sessions','sum'),engaged=('engaged_sessions','sum')).reset_index()
    countries['engagement_pct']=100*countries.engaged/countries.sessions.clip(lower=1)
    top=countries.nlargest(12,'sessions').sort_values('sessions')
    st.plotly_chart(px.bar(top,x='sessions',y='country',orientation='h',title='Twelve largest countries by reported detailed sessions',labels={'country':'','sessions':'Sessions'}),use_container_width=True)
    st.caption('Country counts may include automated or misclassified traffic and should not be interpreted as the geographic distribution of verified humans.')
    monthly=detail.groupby(['page','month']).agg(sessions=('sessions','sum'),engaged=('engaged_sessions','sum')).reset_index()
    monthly['engagement_pct']=100*monthly.engaged/monthly.sessions.clip(lower=1)
    month_fig=px.line(monthly,x='month',y='engagement_pct',color='page',markers=True,title='Engagement by month number, detailed records',labels={'month':'Month number (year unknown)','engagement_pct':'Engagement rate (%)','page':'Page'})
    month_fig.update_xaxes(dtick=1)
    st.plotly_chart(month_fig,use_container_width=True)
    st.warning('Month numbers are not a reliable single-year time series. The exported reporting window spans more than one calendar year; month/day values cannot establish chronological order.')
    device=detail.groupby(['page','device']).agg(sessions=('sessions','sum'),engaged=('engaged_sessions','sum')).reset_index()
    device['engagement_pct']=100*device.engaged/device.sessions.clip(lower=1)
    st.plotly_chart(px.bar(device,x='page',y='engagement_pct',color='device',barmode='group',title='Engagement by page and device — detailed records'),use_container_width=True)
    with st.expander('Data quality audit and source trace'):
        audit=D['data_audit_summary']
        st.dataframe(audit,use_container_width=True,hide_index=True)
        st.caption('Source row numbers and original worksheet labels are preserved in the detailed CSV for auditability.')
        st.download_button('Download detailed records CSV',detail.to_csv(index=False).encode('utf-8'),'usda_filtered_detailed_records.csv','text/csv')

with sections[2]:
    st.subheader('Suspicious traffic screening')
    st.info('**What is flagged?** The screening rules flag **grouped session records** that look unusual—not identified visitors, IP addresses, or confirmed bots. A flagged record may include genuine human visits.')
    st.write('A grouped record is **high suspicion** only when it has (1) a session count at or above the 99th percentile within its page/device group (minimum 50), (2) average session duration ≤10 seconds, and (3) bounce rate ≥75%. This is a heuristic, not a verified bot classifier.')
    b= strict[['page','raw_sessions','high_suspicion_rows','high_suspicion_sessions','high_suspicion_share_pct','raw_engagement_pct','engagement_pct_strict','engagement_pct_broad']].copy()
    b.columns=['Page','Detailed sessions','High-suspicion rows','Sessions in flagged rows','Flagged session share (%)','All detail engagement (%)','Excluding high-suspicion (%)','Broader screen (%)']
    st.dataframe(b,use_container_width=True,hide_index=True)
    ch=strict.melt(id_vars='page',value_vars=['raw_engagement_pct','engagement_pct_strict','engagement_pct_broad'],var_name='Scenario',value_name='Engagement (%)')
    ch['Scenario']=ch['Scenario'].map({'raw_engagement_pct':'All detailed records','engagement_pct_strict':'Exclude high suspicion','engagement_pct_broad':'Broader screening'})
    st.plotly_chart(px.bar(ch,x='page',y='Engagement (%)',color='Scenario',barmode='group',title='Sensitivity of engagement estimates to traffic screening'),use_container_width=True)
    st.warning('Radio detailed rows total 8,715,808 sessions versus 6,788,432 in its separate summary. The source discrepancy remains unresolved.')
    with st.expander('Inspect high-suspicion source records'):
        flags=D['flagged_grouped_records']
        flags=flags[flags.page.isin(selection)].sort_values('sessions',ascending=False)
        st.dataframe(flags,use_container_width=True,hide_index=True)
        st.caption('All flagged groups are recorded explicitly. A flagged group can contain both automated and genuine sessions.')

with sections[3]:
    st.subheader('Predictive factors')
    i=importance[(importance.scenario==scenario)].sort_values('permutation_mae_increase_pp',ascending=True)
    f=px.bar(i,x='permutation_mae_increase_pp',y='predictor',orientation='h',labels={'permutation_mae_increase_pp':'Increase in held-out error (percentage points)','predictor':''},title='Permutation importance — model reliance, not causal effects')
    st.plotly_chart(f,use_container_width=True)
    st.write('The baseline model is regularized binomial-response logistic regression, using page, device, geographic bucket and month as predictors. Outcome: **engaged sessions out of total sessions** in an aggregated record.')
    with (DATA/'model_validation_results.json').open() as fh:results=json.load(fh)
    m=next(x for x in results['models'] if x['scenario']==scenario)
    c1,c2,c3=st.columns(3)
    c1.metric('Baseline held-out MAE',f"{m['baseline']['mae_percentage_points_cap200']:.2f} pp")
    c2.metric('Regression held-out MAE',f"{m['model']['mae_percentage_points_cap200']:.2f} pp")
    c3.metric('Relative MAE reduction',f"{100*(m['baseline']['mae_percentage_points_cap200']-m['model']['mae_percentage_points_cap200'])/m['baseline']['mae_percentage_points_cap200']:.1f}%")
    st.caption('Primary error metric weights each grouped row by up to 200 effective sessions. The model has meaningful remaining error and no verified chronological validation.')
    v=validation[(validation.scenario==scenario)&validation.page.isin(selection)].copy()
    st.dataframe(v[['page','n_rows','sessions','engagement_actual_pct','mae_percentage_points_cap200','mean_predicted_pct']].rename(columns={'page':'Page','n_rows':'Held-out rows','sessions':'Held-out sessions','engagement_actual_pct':'Observed engagement (%)','mae_percentage_points_cap200':'Held-out error (pp)','mean_predicted_pct':'Mean modeled engagement (%)'}),use_container_width=True,hide_index=True)

with sections[4]:
    st.subheader('Evidence-supported page/device candidate profiles')
    st.info('**Visitors vs. sessions:** These are **grouped website sessions** categorized by page and device, not unique visitors or tracked individuals. Lower engagement is a reason to investigate, not evidence that someone failed to find information.')
    with st.expander('How would USDA know whether visitors were well-served?'):
        st.markdown('''
**What the current data shows:** Engagement rates and modeled probabilities for groups of sessions.

**What it cannot show:** Whether a specific visitor found the answer they needed, completed a service task, or returned repeatedly to the same page because they were unsuccessful.

**What USDA could measure next:** Task-completion events (such as submitting a form or downloading a resource), on-site search reformulations, navigation-path loops, optional task-success surveys, and privacy-conscious repeat-visit patterns.

**How to interpret time:** A quick exit can mean either success or frustration; longer engagement can mean productive research or difficulty. These interpretations must be validated, not assumed.
''')
    if len(seg):
        fig=px.scatter(seg,x='predicted_engagement_pct_cap200',y='observed_engagement_pct',size='test_sessions',color='page',hover_name='segment',size_max=42,labels={'predicted_engagement_pct_cap200':'Mean predicted engagement (%) • capped weights','observed_engagement_pct':'Observed engagement (%)'},title='Held-out traffic groups: observed versus modeled engagement')
        fig.add_shape(type='line',x0=0,y0=0,x1=100,y1=100,line=dict(dash='dash',color='gray'))
        st.plotly_chart(fig,use_container_width=True)
        st.subheader('Potential friction map (engagement proxy)')
        heat=seg.pivot_table(index='page',columns='device',values='observed_engagement_pct',aggfunc='first').reindex(index=[p for p in PAGES if p in selection])
        st.plotly_chart(px.imshow(heat,labels={'x':'Device','y':'Page','color':'Observed engagement (%)'},zmin=0,zmax=100,color_continuous_scale='RdYlGn',text_auto='.1f',aspect='auto'),use_container_width=True)
        st.caption('Color reflects observed engagement in the held-out group; it does **not** measure navigation friction, accessibility, or task completion directly.')
        st.subheader('Candidate service recommendations')
        pick=st.selectbox('Select traffic group',seg['segment'].tolist(),index=seg['segment'].tolist().index('Radio / desktop') if 'Radio / desktop' in seg['segment'].tolist() else 0)
        r=seg[seg.segment==pick].iloc[0];focus,action,priority,note=recommendation(r.page,r.device)
        a,b,c=st.columns(3)
        a.metric('Held-out sessions',f"{r.test_sessions:,.0f}")
        b.metric('Observed engagement',f"{r.observed_engagement_pct:.1f}%")
        c.metric('Mean model prediction',f"{r.predicted_engagement_pct_cap200:.1f}%")
        st.markdown(f'**Service focus:** {focus}  \n**Proposed test/action:** {action}  \n**Evidence caveat:** {note}')
        st.dataframe(seg[['segment','test_sessions','observed_engagement_pct','predicted_engagement_pct_cap200','priority','suggested_action']].rename(columns={'segment':'Group','test_sessions':'Held-out sessions','observed_engagement_pct':'Observed engagement (%)','predicted_engagement_pct_cap200':'Mean prediction (%)','priority':'Suggested priority','suggested_action':'Action to test'}),hide_index=True,use_container_width=True)

with sections[5]:
    st.subheader('Strategic AI assistant')
    st.caption('AI integration: Groq / OpenAI compatible • Accuracy update v2 • December 2026')
    st.write('Ask about model interpretation, traffic-quality scenarios, and evidence-supported service actions. The assistant distinguishes **sessions from unique visitors** and **engagement from verified task success**.')
    # Accept either Groq or OpenAI credentials; prefer Groq when both exist.
    def get_secret(name, default=''):
        value=os.environ.get(name, default)
        try:
            value=st.secrets.get(name, value)
        except Exception:
            pass
        return value
    groq_key=get_secret('GROQ_API_KEY')
    openai_key=get_secret('OPENAI_API_KEY')
    provider='Groq' if groq_key else 'OpenAI'
    key=groq_key or openai_key
    model=get_secret('GROQ_MODEL', 'openai/gpt-oss-20b') if groq_key else get_secret('OPENAI_MODEL','gpt-4.1-mini')
    if not key:
        st.warning('**AI connection not configured.** Set GROQ_API_KEY in Streamlit Cloud Secrets to use Groq (or OPENAI_API_KEY to use OpenAI).')
        st.code('GROQ_API_KEY = "gsk_your_key_here"\nGROQ_MODEL = "openai/gpt-oss-20b"',language='toml')
    else:
        st.caption(f'AI provider configured: {provider} • Model: {model}')
        try:
            from openai import OpenAI
            if 'messages' not in st.session_state:st.session_state.messages=[]
            for msg in st.session_state.messages:
                with st.chat_message(msg['role']):st.markdown(msg['content'])
            q=st.chat_input('Ask USDA a strategic question…')
            if q:
                st.session_state.messages.append({'role':'user','content':q})
                with st.chat_message('user'):st.markdown(q)
                # Calculate gaps in code so the language model never has to infer signs.
                groups_for_ai=seg.copy()
                if len(groups_for_ai):
                    groups_for_ai['predicted_minus_observed_pp']=(
                        groups_for_ai['predicted_engagement_pct_cap200']-
                        groups_for_ai['observed_engagement_pct']
                    ).round(2)
                    groups_for_ai['gap_definition']='predicted engagement minus observed engagement (percentage points)'
                facts={
                    'scope':PAGES,
                    'definitions':{
                        'session':'A visit/session, not a unique person. One person may have multiple sessions.',
                        'engagement_rate':'GA4 engaged sessions divided by total sessions. Under the standard GA4 definition, a session is engaged when it lasts longer than 10 seconds, has at least two page or screen views, OR has a key event. It does not require a primary action or verified task completion.',
                        'permutation_importance':'Increase in held-out capped-weight mean absolute error in percentage points when a predictor is shuffled; indicates model reliance, not causal influence.',
                        'gap':'Predicted engagement percentage minus observed engagement percentage, in percentage points. Positive means observed BELOW predicted; negative means observed ABOVE predicted. No sign should be reversed.',
                    },
                    'bot_screening_method':{
                        'unit':'Grouped page-country-device-date records, not individual sessions, people, IP addresses, or user agents',
                        'high_suspicion_all_three_required':[
                            'Session count at or above within-page/device 99th percentile, with minimum cutoff 50 sessions',
                            'Average session duration no greater than 10 seconds',
                            'Bounce rate at least 75%'
                        ],
                        'not_measured':['User-agent strings','IP addresses','Page-to-page transition speed','Individual click paths','Confirmed bot identities'],
                        'status':'Heuristic flags only; neither flagged nor unflagged traffic is confirmed bot/human',
                        'scenario_note':'Pre/post engagement comparisons are sensitivity analyses on detailed rows, not verified human-only engagement.'
                    },'page_export_summary':page_summary[['page','total_sessions','engagement_rate_pct']].to_dict('records'),
                    'screening_by_page':strict[['page','raw_engagement_pct','engagement_pct_strict','high_suspicion_rows','high_suspicion_share_pct']].to_dict('records'),
                    'importance':i[['predictor','permutation_mae_increase_pp']].to_dict('records'),
                    'model_metrics':{'baseline_mae_pp':m['baseline']['mae_percentage_points_cap200'],'model_mae_pp':m['model']['mae_percentage_points_cap200']},
                    'groups':groups_for_ai[['page','device','test_sessions','observed_engagement_pct','predicted_engagement_pct_cap200','predicted_minus_observed_pp','gap_definition','suggested_action']].to_dict('records') if len(seg) else [],
                    'limitations':results['warnings'],
                    'self_service_interpretation':{
                        'observed':'Grouped session engagement; no direct individual task-success outcome',
                        'not_observed':['Unique visitor paths','Repeated visits by the same person','Task completion','Unsuccessful searches'],
                        'recommended_follow_up':['Track completed forms and relevant resource downloads','Test task completion with representative users','Analyze privacy-safe search reformulation and navigation loops','Use short optional task-success surveys']
                    }}
                system=(
                    'You are the USDA Digital Service Insights analytical assistant. Your job is to provide concise, accurate, decision-useful answers grounded ONLY in PROJECT FACTS (JSON) provided below. '
                    'Never add data sources, thresholds, measurements, validation steps, methods, or numeric claims absent from PROJECT FACTS. '
                    'If something was not measured, plainly say so. Do not invent user agents, IP-level signals, rapid click paths, or individual navigation histories. '
                    'BOT SCREENING: State EXACTLY all three high-suspicion conditions given in bot_screening_method when explaining the implemented procedure; all must be met. '
                    'Flags apply to GROUPED RECORDS that can contain human and automated sessions. Never call flagged records confirmed bots or unflagged records clean/verified humans. '
                    'Describe filtering results as a sensitivity analysis, and distinguish workbook summary statistics from detailed-row scenario totals. '
                    'ENGAGEMENT: Engaged sessions / sessions; standard GA4 criteria are duration >10 seconds OR >=2 page/screen views OR a key event. '
                    'A primary action or verified task completion is NOT required. Engagement does NOT prove self-service success. '
                    'USER GROUPS: Page/device segments are not individual personas, and lower engagement does NOT prove poor service, usability failure, or a cause. '
                    'Do not claim that Radio discoverability, traffic-source problems, or Veterans service failures were observed; frame these as TESTABLE hypotheses. '
                    'GAPS: Use supplied predicted_minus_observed_pp values and their exact definition. Positive = predicted higher than observed, negative = observed higher than predicted. '
                    'Do not mix up a signed gap with absolute magnitude or treat an apparent gap as definitive under-service. '
                    'MODEL: Predictor importance is permutation error increase, NOT a causal effect or proof of who needs help. '
                    'When suggesting improvements, explicitly separate observed evidence, uncertain interpretation, and a test USDA could run. '
                    'Suggest task-completion testing, privacy-safe path analysis, search reformulation measures, and optional feedback to assess whether visitors found what they needed. '
                    'Sessions are not unique visitors; repeat visits by the same person cannot be tracked here. '
                    'The Radio summary/detail discrepancy remains unresolved. Do not make up recent system-wide GSA totals when not supplied. '
                    'If asked for rankings, quote only present values and say when a requested group is not included in the filtered context. '
                    'Prefer brief explanations; use tables only when they help; give metric labels and percentage-point units correctly.'
                )
                try:
                    client=OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1") if groq_key else OpenAI(api_key=key)
                    messages=[{'role':'system','content':system+'\nPROJECT FACTS (JSON): '+json.dumps(facts)}]+st.session_state.messages[-8:]
                    response=client.chat.completions.create(model=model,messages=messages,temperature=0.2,max_tokens=600)
                    answer=response.choices[0].message.content or 'No answer returned.'
                except Exception as e:answer=f'AI service unavailable: {type(e).__name__}. Check the configured model, credentials and deployment logs.'
                st.session_state.messages.append({'role':'assistant','content':answer})
                with st.chat_message('assistant'):st.markdown(answer)
        except ImportError:st.error('The openai dependency is not installed. Install requirements.txt.')

with sections[6]:
    st.subheader('Analytical limitations and audit trail')
    st.markdown('''
- **Unit of analysis:** grouped webpage × country × device × month/day records, comprising **sessions (visits), not unique visitors (people)**. The dataset cannot track a person's repeated visits.
- **Engagement outcome:** engaged sessions divided by sessions. This is not verified self-service task completion.
- **Model:** regularized logistic regression; 200 effective-trial maximum per record to reduce spike dominance.
- **Bot heuristic:** top-1% sessions within page/device plus ≤10s session duration and ≥75% bounce rate; no ground-truth bot label.
- **Data quality:** Radio details (8,715,808 sessions) disagree with summary (6,788,432 sessions). Other page summaries can also differ slightly.
- **Validation:** date-group holdout, not chronological forecasting because source records lack consistent year.
- **Interpretation:** permutation importance measures model reliance, not causes; recommendations need usability testing.
- **Scope:** GSA agency-wide data must be sourced separately from the six-page workbook.
''')
    st.caption('Working sources: original USDA workbook, phase 1 extraction, phase 2 rule-based screening, phase 3 held-out model outputs. Supporting methodology is in the accompanying scripts and README.')
