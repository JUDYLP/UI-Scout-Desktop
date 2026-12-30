"""Accuracy, mapping, prompt isolation, journal continuity and coverage checks."""
from .stats import *
def load(p):return json.loads(p.read_bytes())
def check(name):
    folder=D/name
    lock=load(folder/'lock.json')
    audit=load(R/name/'audit.json')
    assert audit['status']=='complete'
    assert audit['lock']==sha(folder/'lock.json')==sha(R/(name+'-lock.json'))
    assert audit['analysis']==sha('v24/stats.py')
    for p,d in lock['files'].items():
        assert sha(p)==d,p
    questions=load(folder/'questions.json')
    refs={q['id']:q for q in questions}
    assert len(refs)==len(questions)==lock['n']
    arms={'base':{'A'},'v3':{'A'},'owl':{'A'}}
    if name=='pro01':
        for m in ('v3','owl'):arms[m].update('mid B C D E same high native'.split())
        arms['v23']={'A'}
    failures=Counter()
    journal={}
    for m,conditions in arms.items():
        path=folder/f'raw-{m}.jsonl'
        assert sha(path)==audit['raw'][path.name]
        for rec in lines(path):
            k=(m,rec['id'],rec['arm'])
            assert k not in journal and k[1] in refs and k[2] in conditions
            result=rec['result']
            journal[k]=result
            if result['status']!='ok':failures[(m,k[2],result['status'])]+=1
        assert all((m,u,a) in journal for u in refs for a in conditions)
    assert all(set(r)=={'id','image','q','screen','lang','rank','digest'} for r in questions)
    gold=load(folder/'gold.json')
    for r in questions:
        assert r['digest']==gold[r['screen']]['digest']
    if name=='pro01' and (R/'interim493/pro01/audit.json').is_file():
        for p in folder.glob('raw-*.jsonl'):
            digest=load(R/'interim493/pro01/audit.json')['raw'][p.name]
            count={'v3':337}.get(p.stem[4:],52)
            with p.open('rb') as f:
                assert hashlib.sha256(b''.join(f.readline() for _ in range(count))).hexdigest()==digest
    rows=load(R/name/'results.json')
    assert len(rows)==len(journal)+(104 if name=='pro01' else 0)
    observed=set()
    for x in rows:
        u=x['id']
        a=x['arm']
        m=x['model']
        assert (m,u,a) not in observed
        observed.add((m,u,a))
        z=journal[m,u,'A']
        if a=='F':
            selected=journal[m,u,'C'] if z['point'] and (z['confidence'] or 0)<.30 else z
        else:selected=journal[m,u,a]
        for k in ['status','point','raw','views','tokens','confidence','ms']:
            assert x[k]==selected[k]
        assert x['initial']==z['point']
        assert x['bbox']==gold[x['screen']]['bbox']
        assert hit(x['point'],x['bbox'])==x['correct']
        if x['views']:
            assert x['tokens']==sum(math.prod(v['actual'])//1024 for v in x['views'])
            if a in ['C','D','E']:
                assert x['crop']==crop_box(x['size'],x['initial'])
                assert x['views'][-1]['box']==x['crop']
            if x['point'] and a!='native':
                assert x['point']==project(x['pair'],x['views'][-1]['box'])
            if x['calls']==2:assert abs(x['total_ms']-z['ms']-x['ms'])<1e-5
    for (m,a),v in groups(rows,'model','arm').items():
        assert len(v)==len(refs)
        s=summary(v)
        assert s['fixed']-s['broken']==s['hits']-sum(r['initial_ok'] for r in v)
    return dict(raw=len(journal),rows=len(rows),questions=len(questions),non_ok={'/'.join(k):v for k,v in failures.items()})
if __name__=='__main__':
    import sys
    out={}
    for name in sys.argv[1:]:
        out[name]=check(name)
        print(name,out[name],flush=True)
    save(R/'verification.json',out)
