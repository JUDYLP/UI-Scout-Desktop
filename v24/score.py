"""Frozen point scoring, routing and cost accounting. Never imported by the predictor."""
from .core import *
THRESHOLD=0.30
def accept(r):
    return r['status']=='ok' and (r.get('confidence') or 0)>=THRESHOLD
def route(a,c):
    return c if a['point'] and not accept(a) else a
def evaluate(q,g,m,arm,r,a):
    b=g['bbox']
    w,h=g['size']
    tw,th=b[2]-b[0],b[3]-b[1]
    p=r['point']
    correct=hit(p,b)
    prev=hit(a['point'],b)
    multi=arm in ('C','D','E','same','high') or (arm=='F' and r is not a)
    rows=[a,r] if multi else [r]
    views=r['views']
    v=views[-1] if views else None
    crop=v['box'] if v and v['box']!=[0,0,w,h] else None
    effective=None
    if v:
        box=v['box']
        effective=[max(0,min(box[i+2],b[i+2])-max(box[i],b[i]))*v['scale'][i] for i in (0,1)]
    area=tw*th/(w*h)
    err='correct' if correct else ('unknown' if r['status']=='ok' else r['status'])
    rounded=None
    if m=='owl' and arm=='native':
        rounded=hit(r['pair'] or [0,0],[fn(z*1000/n) for z,n,fn in zip(b,[w,h,w,h],[math.floor]*2+[math.ceil]*2)]) if 'pair' in r else False
    return dict(**q,model=m,arm=arm,app=g['app'],category=g['category'],ui=g['ui'],bbox=b,
        size=[w,h],target=[tw,th],area=area,area_bin='tiny' if area<.0001 else 'small' if area<.001 else 'larger',
        display='<=1920' if max(w,h)<=1920 else '1921-3000' if max(w,h)<=3000 else '>3000',
        initial=a['point'],initial_ok=prev,correct=correct,error=err,accepted=accept(r),effective=effective,crop=crop,
        calls=sum(t['status']!='no_initial' for t in rows),total_ms=sum(t['ms'] or 0 for t in rows) if all(t['ms'] is not None for t in rows) else None,
        total_tokens=sum(t['tokens'] or 0 for t in rows) if all(t['tokens'] is not None for t in rows) else None,
        total_peak=max(t['peak'] for t in rows),owl_rounded=rounded,**r)
def scored(name):
    folder=D/name
    questions=json.loads((folder/'questions.json').read_bytes())
    gold=json.loads((folder/'gold.json').read_bytes())
    assert sha(folder/'gold.json')==json.loads((folder/'lock.json').read_bytes())['files'][(folder/'gold.json').as_posix()]
    for path in sorted(folder.glob('raw-*.jsonl')):
        m=path.stem[4:]
        records={}
        for row in lines(path):
            key=row['id'],row['arm']
            assert key not in records
            records[key]=row['result']
        for q in questions:
            uid=q['id']
            a=records.get((uid,'A'))
            if a is None:continue
            for arm in ['A','B','mid','C','D','E','F','same','high','native']:
                r=records.get((uid,arm))
                if arm=='F' and (uid,'C') in records:r=route(a,records[uid,'C'])
                if r is not None:yield evaluate(q,gold[q['screen']],m,arm,r,a)
