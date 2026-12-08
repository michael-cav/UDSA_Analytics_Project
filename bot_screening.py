"""USDA grouped-traffic sensitivity screen (NOT verified bot classification).
Input: Phase-1 extracted page_device_records.csv; source row references retained.
No calendar-year inference or deduplication of otherwise identical dimensions.
"""
import csv, math, collections, json, os
from pathlib import Path
BASE=Path('/mnt/data')
SRC=BASE/'usda_eda/page_device_records.csv'
SUMMARY=BASE/'usda_eda/page_summary.csv'
OUT=BASE/'usda_working'

def percentile(values,p):
    arr=sorted(values)
    if not arr:return 0
    z=(len(arr)-1)*p;k=int(z);frac=z-k
    return arr[k]*(1-frac)+(arr[min(k+1,len(arr)-1)]*frac)

rows=list(csv.DictReader(open(SRC,encoding='utf-8-sig',newline='')))
for r in rows:
    for k in ['sessions','engaged_sessions','source_excel_row','month','day']:
        r[k]=int(float(r[k] or 0))
    for k in ['average_session_duration_seconds','bounce_rate']:
        r[k]=float(r[k] or 0)
summary=list(csv.DictReader(open(SUMMARY,encoding='utf-8-sig',newline='')))
pages=['Homepage','Radio','Press releases','Product of USA','Grants and loans','Veterans']
rows=[r for r in rows if r['page'] in pages]
# Groups reflect vastly different natural traffic volumes across pages and device types.
bygroup=collections.defaultdict(list)
for r in rows:bygroup[(r['page'],r['device'])].append(r['sessions'])
qs={g:{'p99':percentile(v,.99),'p995':percentile(v,.995),'p999':percentile(v,.999),'n':len(v)} for g,v in bygroup.items()}
for r in rows:
    q=qs[(r['page'],r['device'])]
    # Rule 1 uses two independent behavioral anomalies + unusually large count.
    r['high_suspicion']=int(q['n']>=30 and r['sessions']>=max(50,q['p99']) and r['average_session_duration_seconds']<=10 and r['bounce_rate']>=.75)
    # Broader scenario: weaker thresholds, useful only for sensitivity checking.
    r['review_flag']=int(q['n']>=30 and r['sessions']>=max(30,q['p99']) and (r['average_session_duration_seconds']<=15 or r['bounce_rate']>=.75))
    # No inference that a row contains *only* bots; flags refer to mixed aggregates.
    r['bot_screening_label']='High suspicion' if r['high_suspicion'] else ('Review' if r['review_flag'] else 'Not flagged')

def metrics(x):
    sessions=sum(r['sessions'] for r in x)
    engaged=sum(r['engaged_sessions'] for r in x)
    return {'rows':len(x),'sessions':sessions,'engaged_sessions':engaged,'engagement_pct':round(100*engaged/sessions,2) if sessions else None}

out=[]
for page in pages:
    rr=[r for r in rows if r['page']==page]
    base=metrics(rr); strict=metrics([r for r in rr if not r['high_suspicion']]); broad=metrics([r for r in rr if not r['review_flag']]); flag=metrics([r for r in rr if r['high_suspicion']]); review=metrics([r for r in rr if r['review_flag']])
    out.append({'page':page,'raw_rows':base['rows'],'raw_sessions':base['sessions'],'raw_engagement_pct':base['engagement_pct'],
                'high_suspicion_rows':flag['rows'],'high_suspicion_sessions':flag['sessions'], 'high_suspicion_share_pct':round(100*flag['sessions']/base['sessions'],2),
                'remaining_sessions_strict':strict['sessions'],'engagement_pct_strict':strict['engagement_pct'],
                'review_rows':review['rows'],'review_sessions':review['sessions'],'remaining_sessions_broad':broad['sessions'],'engagement_pct_broad':broad['engagement_pct']})

with open(OUT/'bot_sensitivity_by_page.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,out[0].keys());w.writeheader();w.writerows(out)
with open(OUT/'flagged_grouped_records.csv','w',newline='',encoding='utf-8') as f:
    cols=['page','source_sheet','source_excel_row','month','day','country','path','device','sessions','engaged_sessions','average_session_duration_seconds','bounce_rate','bot_screening_label','high_suspicion','review_flag']
    w=csv.DictWriter(f,cols,extrasaction='ignore');w.writeheader();w.writerows([r for r in rows if r['review_flag']])
with open(OUT/'screening_thresholds.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['page','device','n_rows','p99_sessions','p995_sessions','p999_sessions']);
    for (page,device),q in sorted(qs.items()):w.writerow([page,device,q['n'],round(q['p99'],2),round(q['p995'],2),round(q['p999'],2)])
with open(OUT/'data_audit_summary.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['page','summary_sessions','detail_sessions','detail_minus_summary','detail_to_summary_pct','summary_engagement_pct','detail_engagement_pct'])
    for s in summary:
        if s['page'] not in pages:continue
        page=s['page'];rr=[r for r in rows if r['page']==page]; d=metrics(rr);summ=int(s['total_sessions'])
        w.writerow([page,summ,d['sessions'],d['sessions']-summ,round(d['sessions']*100/summ,2),s['engagement_rate_pct'],d['engagement_pct']])
print('SENSITIVITY')
for o in out:print(o)
print('\nTOP FLAGGED')
for r in sorted([r for r in rows if r['review_flag']],key=lambda x:-x['sessions'])[:20]:
    print(r['page'],r['source_excel_row'],r['country'],r['month'],r['day'],r['device'],r['sessions'],round(r['average_session_duration_seconds'],2),round(r['bounce_rate'],3),r['bot_screening_label'])
