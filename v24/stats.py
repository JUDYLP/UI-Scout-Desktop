"""Summarize immutable predictions. Percentages in the JSON are fractions."""
from .score import *
from collections import defaultdict,Counter
import statistics as st,csv,random
def ratio(a,b):return a/b if b else None
def quantile(values,p):
    if values:return sorted(values)[max(0,math.ceil(p*len(values))-1)]
def avg(vals):
    a=[x for x in vals if x is not None]
    return st.mean(a) if a else None
def table(path,rows):
    if not rows:return
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        for r in rows:writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in r.items()})
def groups(rows,*keys):
    out=defaultdict(list)
    for r in rows:out[tuple(r[k] for k in keys)].append(r)
    return out
def summary(rows):
    n=len(rows)
    ok=sum(r['correct'] for r in rows)
    pre=sum(r['initial_ok'] for r in rows)
    fixed=sum(not r['initial_ok'] and r['correct'] for r in rows)
    broken=sum(r['initial_ok'] and not r['correct'] for r in rows)
    changed=sum(not r['initial_ok'] and not r['correct'] and r['point']!=r['initial'] for r in rows)
    same=n-pre-fixed-changed
    accept=sum(r['accepted'] for r in rows)
    failed=sum(r['accepted'] and not r['correct'] for r in rows)
    abstain=sum(r['status']=='abstain' for r in rows)
    times=[r['total_ms'] for r in rows if r['total_ms'] is not None]
    return dict(n=n,hits=ok,accuracy=ok/n,initial=pre/n,fixed=fixed,broken=broken,unchanged_wrong=same,
                other_wrong=changed,repair=ratio(fixed,n-pre),damage=ratio(broken,pre),kept_wrong=ratio(same,n-pre),
                wrong_to_wrong=ratio(changed,n-pre),still_wrong=ratio(n-pre-fixed,n-pre),net=(ok-pre)/n,
                refusal=abstain/n,coverage=accept/n,selective_error=ratio(failed,accept),accepted=accept,
                status=dict(Counter(r['status'] for r in rows)),rounded=avg(r['owl_rounded'] for r in rows),
                calls=avg(r['calls'] for r in rows),tokens=avg(r['total_tokens'] for r in rows),
                timed=len(times),ms=avg(times),p95=quantile(times,.95),qps=ratio(1000*len(times),sum(times)),
                peak=max(r['total_peak'] for r in rows))
def paired(left,right,key='id'):
    import numpy as np
    a={r[key]:r for r in left}
    b={r[key]:r for r in right}
    if not a or a.keys()!=b.keys() or len(a)!=len(left) or len(b)!=len(right):raise ValueError('unpaired or duplicate')
    by=defaultdict(list)
    for k in sorted(a):
        assert a[k]['digest']==b[k]['digest']
        by[a[k]['app']].append(int(a[k]['correct'])-int(b[k]['correct']))
    rng=np.random.default_rng(SEED)
    sums=np.array([sum(v) for v in by.values()])
    n=np.array([len(v) for v in by.values()])
    ix=rng.integers(0,len(by),size=(10000,len(by)))
    boot=sums[ix].sum(axis=1)/n[ix].sum(axis=1)
    obs=int(sums.sum())
    null=(rng.choice([-1,1],(20000,len(by)))*sums).sum(axis=1)
    return dict(n=len(a),clusters=len(by),wins=sum(d==1 for v in by.values() for d in v),losses=sum(d==-1 for v in by.values() for d in v),
              delta=obs/len(a),lo=float(np.quantile(boot,.025)),hi=float(np.quantile(boot,.975)),p=float((1+(abs(null)>=abs(obs)).sum())/20001))
def analyze(name,rows=None,complete=True):
    if rows is None:rows=list(scored(name))
    data=groups(rows,'model','arm')
    out=R/name
    out.mkdir(exist_ok=True,parents=True)
    n=json.loads((D/name/'lock.json').read_bytes())['n']
    if complete:
        expected={(m,'A') for m in ('base','v3','owl')}
        if name.startswith('pro'):
            expected.add(('v23','A'))
            expected.update((m,a) for m in ('v3','owl') for a in ('mid','B','C','D','E','same','high','F','native'))
        if set(data)!=expected or any(len(v)!=n for v in data.values()):raise ValueError('incomplete '+name)
    metrics=[dict(model=m,arm=a,**summary(v)) for (m,a),v in data.items()]
    sub=[]
    for field in ('lang','ui','app','category','area_bin','display','error'):
        for (m,a,val),v in groups(rows,'model','arm',field).items():
            sub.append(dict(model=m,arm=a,field=field,value=val,n=len(v),hits=sum(x['correct'] for x in v),accuracy=avg(x['correct'] for x in v)))
    comp=[]
    def compare(m,a,j,b):
        x,y=data.get((m,a),[]),data.get((j,b),[])
        if len(x)==len(y)==n:comp.append(dict(left=m+'/'+a,right=j+'/'+b,**paired(x,y)))
    for m,j in [('owl','v3'),('v3','base'),('v23','base'),('owl','base')]:
        for a in (['A','B','native'] if j=='v3' else ['A']):compare(m,a,j,a)
    for m in ('v3','owl'):
        for a,b in [('mid','A'),('B','A'),('same','A'),('high','B'),('E','C'),('D','C'),('C','A'),('D','A'),('E','A'),('F','A'),('native','A')]:compare(m,a,m,b)
    for (m,a),v in data.items():
        if len(v)==n and len(set(x['lang'] for x in v))==2:
            comp.append(dict(left=m+'/'+a+'/cn',right=m+'/'+a+'/en',**paired([x for x in v if x['lang']=='cn'],[x for x in v if x['lang']=='en'],'screen')))
    for k,t in (('results',rows),('metrics',metrics),('groups',sub),('paired',comp)):
        save(out/(k+'.json'),t)
        table(out/(k+'.csv'),t)
    save(out/'audit.json',dict(lock=sha(D/name/'lock.json'),raw={p.name:sha(p) for p in (D/name).glob('raw-*.jsonl')},analysis=sha(Path(__file__)),status='complete' if complete else 'interim'))
    return metrics,comp
if __name__=='__main__':
    import sys
    for name in sys.argv[1:]:analyze(name)
