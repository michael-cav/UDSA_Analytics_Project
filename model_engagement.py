"""USDA Step 3: reproducible grouped engagement modeling. Not individual user prediction.
Outcome=engaged_sessions / sessions, binomial response. Bot screen is a sensitivity scenario,
not a verified human/bot label. Dates contain month/day, year incompletely known.
"""
from pathlib import Path
import csv, hashlib, json, collections
import numpy as np
from scipy import sparse
from sklearn.preprocessing import OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import mean_absolute_error
import joblib

ROOT=Path('/mnt/data'); OUT=ROOT/'usda_working'; SOURCE=ROOT/'usda_eda/page_device_records.csv'
PAGES=['Homepage','Radio','Press releases','Product of USA','Grants and loans','Veterans']

def load():
    rows=[]
    with SOURCE.open(newline='',encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['page'] not in PAGES:continue
            try:
                n=int(float(r['sessions'])); y=int(float(r['engaged_sessions']))
                if n<=0 or not 0<=y<=n:continue
                r['n']=n;r['y']=y
                r['month']=int(float(r['month']));r['day']=int(float(r['day']))
                r['duration']=float(r['average_session_duration_seconds'] or 0)
                r['bounce']=float(r['bounce_rate'] or 0)
                rows.append(r)
            except (ValueError,TypeError):continue
    return rows

def pctl(x,p):return np.quantile(np.asarray(x,dtype=float),p)

def screen(rows):
    groups=collections.defaultdict(list)
    for r in rows:groups[(r['page'],r['device'])].append(r['n'])
    cutoff={g:max(50,pctl(v,.99)) for g,v in groups.items() if len(v)>=30}
    for r in rows:
        r['high_suspicion']=bool(r['n']>=cutoff.get((r['page'],r['device']),float('inf')) and r['duration']<=10 and r['bounce']>=.75)
    return rows

def split(r):
    # Date keys 1..366; no leakage of identical month/day across train and test.
    code=f"{r['month']:02d}-{r['day']:02d}".encode()
    return int(hashlib.sha256(code).hexdigest()[:8],16)%5==0

def featurize(rows,top_countries):
    return np.array([[r['page'], r['device'], r['country'] if r['country'] in top_countries else 'Other countries',str(r['month'])] for r in rows],dtype=object)

def ll(y,n,p,w):
    q=np.clip(p,1e-6,1-1e-6)
    return float(np.sum(w*(-(y/n)*np.log(q)-(1-y/n)*np.log(1-q)))/sum(w))

def metrics(rows,p):
    n=np.array([r['n'] for r in rows],dtype=float);y=np.array([r['y'] for r in rows],dtype=float)
    rates=y/n
    cap=np.minimum(n,200)
    return {'n_rows':len(rows),'sessions':int(n.sum()),'engagement_actual_pct':round(100*y.sum()/n.sum(),2),
            'mae_percentage_points_unweighted':round(100*np.mean(abs(rates-p)),3),
            'mae_percentage_points_cap200':round(100*np.average(abs(rates-p),weights=cap),3),
            'mae_percentage_points_session_weighted':round(100*np.average(abs(rates-p),weights=n),3),
            'logloss_cap200':round(ll(y,n,p,cap),5)}

def fit(rows,name,write_model):
    train=[r for r in rows if not split(r)];test=[r for r in rows if split(r)]
    countries=collections.Counter(r['country'] for r in train)
    top=set(x for x,_ in countries.most_common(15))
    enc=OneHotEncoder(handle_unknown='ignore',sparse_output=True)
    Xtr=enc.fit_transform(featurize(train,top)); Xte=enc.transform(featurize(test,top))
    ntr=np.asarray([r['n'] for r in train],dtype=float)
    ytr=np.asarray([r['y'] for r in train],dtype=float)
    capped=np.minimum(ntr,200.)
    rate=ytr/ntr
    X=sparse.vstack((Xtr,Xtr),format='csr')
    target=np.r_[np.ones(len(train),dtype=int),np.zeros(len(train),dtype=int)]
    weights=np.r_[capped*rate,capped*(1-rate)]
    # Regularized logistic regression on two weighted responses per group.
    clf=LogisticRegression(C=0.5,max_iter=300,solver='lbfgs',tol=1e-5)
    clf.fit(X,target,sample_weight=weights)
    pred=clf.predict_proba(Xte)[:,1]
    mu=np.average(ytr/ntr,weights=capped)
    baseline=np.repeat(mu,len(test))
    print(name,'train/test',len(train),len(test),'baseline',metrics(test,baseline),'model',metrics(test,pred),flush=True)
    # Permutation importance: change in held-out grouped-weight MAE. 5 repeats.
    Xt=featurize(test,top)
    rng=np.random.default_rng(2026)
    test_y=np.array([r['y']/r['n'] for r in test])
    tw=np.minimum(np.array([r['n'] for r in test]),200)
    base_mae=np.average(abs(test_y-pred),weights=tw)
    imp=[]
    for col,namecol in enumerate(['Page','Device','Geography','Month']):
        deltas=[]
        for _ in range(5):
            temp=Xt.copy()
            temp[:,col]=temp[rng.permutation(len(test)),col]
            p=clf.predict_proba(enc.transform(temp))[:,1]
            deltas.append(100*(np.average(abs(test_y-p),weights=tw)-base_mae))
        imp.append({'scenario':name,'predictor':namecol,'permutation_mae_increase_pp':round(float(np.mean(deltas)),3),
                    'range_min_pp':round(float(min(deltas)),3),'range_max_pp':round(float(max(deltas)),3)})
    bypage=[]
    for page in PAGES:
        idx=[i for i,r in enumerate(test) if r['page']==page]
        if idx:
            k=[test[i] for i in idx]
            pp=pred[idx]
            bypage.append({'scenario':name,'page':page,**metrics(k,pp),'mean_predicted_pct':round(float(100*np.average(pp,weights=np.minimum([r['n'] for r in k],200))),2)})
    # Observed not modeled strata as initial profile candidates; no claims of usability.
    profiles=[]
    for page in PAGES:
      for device in ['mobile','desktop','tablet']:
        k=[i for i,r in enumerate(test) if r['page']==page and r['device']==device]
        if len(k)<5:continue
        sub=[test[i] for i in k]
        n=sum(r['n'] for r in sub);y=sum(r['y'] for r in sub)
        profiles.append({'scenario':name,'page':page,'device':device,'test_rows':len(k),
                         'test_sessions':n,'observed_engagement_pct':round(100*y/n,2),
                         'predicted_engagement_pct_cap200':round(100*float(np.average(pred[k],weights=np.minimum([r['n'] for r in sub],200))),2)})
    result={'scenario':name,'train_rows':len(train),'test_rows':len(test),'train_date_groups':len(set((r['month'],r['day']) for r in train)),
            'test_date_groups':len(set((r['month'],r['day']) for r in test)),
            'baseline':metrics(test,baseline),'model':metrics(test,pred),
            'train_total_sessions':sum(r['n'] for r in train),'test_total_sessions':sum(r['n'] for r in test),
            'flagged_sessions_removed':None}
    if write_model:
        joblib.dump({'model':clf,'encoder':enc,'countries':sorted(top),'columns':['page','device','geography_bucket','month'],
                     'note':'Grouped probabilities, not individual users; 200 max effective sessions per row.'},OUT/'engagement_model_screened.joblib')
    return result,imp,bypage,profiles

def write_csv(name,rows):
    with (OUT/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)

if __name__=='__main__':
    all_rows=screen(load())
    raw_result,raw_imp,raw_pages,raw_profiles=fit(all_rows,'All extracted detailed records',False)
    screened=[r for r in all_rows if not r['high_suspicion']]
    sc_result,sc_imp,sc_pages,sc_profiles=fit(screened,'High-suspicion rows excluded',True)
    sc_result['flagged_sessions_removed']=sum(r['n'] for r in all_rows if r['high_suspicion'])
    results={'warnings':['Radio detailed records do not reconcile with exported summary; model uses detailed rows only.',
                         'Month/day lack reliable calendar year; held-out date-group validation is not chronological.',
                         'Suspicion flags are not verified bots; screen is a sensitivity scenario.',
                         'Session duration, bounce, views/session, engaged sessions and related outcome-derived variables are NOT model predictors.',
                         'Aggregated rows cannot support individual user claims or prove task completion.',
                         'Models are predictive associations, not causal effects.'],
             'models':[raw_result,sc_result]}
    (OUT/'model_validation_results.json').write_text(json.dumps(results,indent=2))
    write_csv('predictor_importance.csv',raw_imp+sc_imp)
    write_csv('model_validation_by_page.csv',raw_pages+sc_pages)
    write_csv('profile_candidates.csv',raw_profiles+sc_profiles)
    print('IMPORTANCE',json.dumps(raw_imp+sc_imp,indent=2),flush=True)
