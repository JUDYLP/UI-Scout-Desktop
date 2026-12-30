"""ScreenSpot-Pro coverage extension. Never re-run a pilot baseline."""
from .core import *
from .stats import analyze,groups,table,summary,paired,scored,avg
from collections import Counter
import sys,random,importlib.metadata as md
SOURCE=D/'pro01'
FULL=D/'full'
MS=('base','v3','owl')
def read(p):return json.loads(p.read_bytes())
def prior(m):
    return [r for r in lines(SOURCE/f'raw-{m}.jsonl') if r['arm']=='A']
def freeze():
    if (FULL/'lock.json').exists():raise FileExistsError(FULL)
    lock=read(SOURCE/'lock.json')
    if sha(SOURCE/'lock.json')!=sha(R/'pro01-lock.json'):raise ValueError('parent lock')
    assert all(md.version(k)==s for k,s in lock['software'].items())
    files=lock['files']
    for path,d in files.items():
        if sha(path)!=d:raise ValueError(path)
    for leaf in ('questions.json','gold.json'):files.pop((SOURCE/leaf).as_posix())
    inventory=read(D/'pro-sha256.json')
    assert sha(D/'pro-sha256.json')==read(R/'integrity.json')['inventory']
    questions=[]
    keys={}
    for p in sorted((D/'pro/annotations').glob('*.json')):
        assert p.as_posix() in files
        a=read(p)
        random.Random(SEED).shuffle(a)
        for rank,r in enumerate(a):
            img='pro/images/'+r['img_filename'].removeprefix('images/')
            uid=f'{p.stem}-{rank:03d}'
            digest=inventory[img]
            keys[uid]=dict(app=p.stem,category=r['group'],ui=r['ui_type'],bbox=r['bbox'],size=r['img_size'],digest=digest,source=r['id'])
            for lang,q in [('en',r['instruction']),('cn',r['instruction_cn'])]:
                questions.append(dict(id=uid+'-'+lang,screen=uid,image=img,lang=lang,q=q,rank=rank,digest=digest))
    questions.sort(key=lambda x:(x['rank'],x['id']))
    assert len(keys)==1581 and len(questions)==len({q['id'] for q in questions})==3162
    assert questions[:52]==read(SOURCE/'questions.json')
    assert all(keys[k]==g for k,g in read(SOURCE/'gold.json').items())
    assert len({q['digest'] for q in questions})==1551
    save(FULL/'questions.json',questions)
    save(FULL/'gold.json',keys)
    first={q['id'] for q in questions[:52]}
    for m in MS:
        raw=prior(m)
        assert len(raw)==52 and {r['id'] for r in raw}==first
        p=FULL/f'raw-{m}.jsonl'
        if p.exists():
            assert list(lines(p))==raw
        else:
            with p.open('x',encoding='utf8') as f:
                for r in raw:f.write(json.dumps(r,ensure_ascii=False)+'\n')
        save(FULL/f'seed-{m}.json',raw)
    for p in [FULL/'questions.json',FULL/'gold.json',D/'pro-sha256.json',R/'FULL_PROTOCOL.md',Path('v24/expand.py'),Path('v24/stats.py'),*sorted(FULL.glob('seed-*.json'))]:
        files[p.as_posix()]=sha(p)
    lock.update(name='full',n=3162,source=sha(SOURCE/'lock.json'),reused_per_model=52)
    save(FULL/'lock.json',lock)
    save(R/'full-lock.json',lock)
    print('locked',len(questions),sha(FULL/'lock.json'))
def report():
    lock=read(FULL/'lock.json')
    assert sha(FULL/'lock.json')==sha(R/'full-lock.json')
    expected={(q['id'],'A') for q in read(FULL/'questions.json')}
    for m in MS:
        raw=list(lines(FULL/f'raw-{m}.jsonl'))
        assert len(raw)==3162 and {(r['id'],r['arm']) for r in raw}==expected
        assert raw[:52]==prior(m)==read(FULL/f'seed-{m}.json')
    rows=list(scored('full'))
    analyze('full',rows)
    result=[]
    contrasts=[]
    for subset,sub in [('all',rows),('new',[x for x in rows if x['rank']>0])]:
        for lng in ['both','en','cn']:
            data=groups([r for r in sub if lng=='both' or r['lang']==lng],'model')
            for (m,),v in data.items():
                macro=avg(avg(x['correct'] for x in z) for z in groups(v,'app').values())
                result.append(dict(subset=subset,model=m,lang=lng,macro=macro,**summary(v)))
            for a,b in [('owl','v3'),('v3','base'),('owl','base')]:
                contrasts.append(dict(subset=subset,lang=lng,left=a,right=b,**paired(data[a,],data[b,])))
    for k,values in [('coverage',result),('contrasts',contrasts)]:
        save(R/'full'/(k+'.json'),values)
        table(R/'full'/(k+'.csv'),values)
    print('complete',len(rows))
if __name__=='__main__':{'freeze':freeze,'report':report}[sys.argv[1]]()
