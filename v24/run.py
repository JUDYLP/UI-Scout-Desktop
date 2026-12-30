"""Re-enter the same command to resume. Each model sees images and questions only."""
from .engine import *
import sys
def resume(path):
    if not path.exists():return {}
    with path.open('rb+') as f:
        while True:
            pos=f.tell()
            line=f.readline()
            if not line:break
            if not line.endswith(b'\n'):
                path.with_suffix('.partial-'+str(time.time_ns())).write_bytes(line)
                f.truncate(pos)
                break
    out={}
    for r in lines(path):
        k=r['id'],r['arm']
        assert k not in out
        out[k]=r['result']
    return out
def execute(name,stages):
    folder=D/name
    lock=json.loads((folder/'lock.json').read_bytes())
    assert sha(folder/'lock.json')==sha(R/(name+'-lock.json'))
    for p,d in lock['files'].items():
        if p.endswith('gold.json') or 'annotations/' in p or 'instruction/' in p or p.endswith('_v2.json'):continue
        if sha(p)!=d:raise ValueError('Changed since freeze: '+p)
    questions=json.loads((folder/'questions.json').read_bytes())
    for q in questions:
        if sha(D/q['image'])!=q['digest']:raise ValueError(q['image'])
    for stage in stages:
        jobs={'baseline':[(m,['A']) for m in ['base','v3','owl','v23']],
              'research':[(m,['mid','B','C','D','E','same','high']) for m in ['v3','owl']],
              'native':[('v3',['native']),('owl',['native'])],
              'additional':[(m,['A']) for m in ['base','v3','owl']]}[stage]
        for name_m,arms in jobs:
            path=folder/f'raw-{name_m}.jsonl'
            records=resume(path)
            todo=[q for q in questions if any((q['id'],a) not in records for a in arms)]
            if not todo:continue
            print(time.ctime(),stage,name_m,len(todo),flush=True)
            model=Engine(name_m)
            model.predict(dev(),'Click Export','A')
            with path.open('a',encoding='utf8') as f:
                for i,q in enumerate(todo,1):
                    uid=q['id']
                    with Image.open(D/q['image']) as img:im=img.convert('RGB')
                    for a in arms:
                        if (uid,a) in records:continue
                        r=model.safe(im,q['q'],a,records.get((uid,'A')))
                        f.write(json.dumps(dict(id=uid,arm=a,result=r),ensure_ascii=False)+'\n')
                        f.flush()
                        records[uid,a]=r
                        if r['status']=='exception':raise RuntimeError('See forensic record')
                    if i%5==0 or i==len(todo):print(time.ctime(),stage,name_m,i,'/',len(todo),flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()
if __name__=='__main__':execute(sys.argv[1],sys.argv[2:])
