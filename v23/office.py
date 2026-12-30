"""Whole-document inference. Page ranking and two independent pixel reads."""
import torch,time
from pathlib import Path
from v22.office import rank,focus
from .net import predict
from .common import *

def single(model,arm,job,card,dest):
    start=time.monotonic()
    pages=[dict(p,image=str(D/p['image'])) for p in card['pages']]
    scores=rank(model,job,pages)
    index=max(range(len(scores)),key=scores.__getitem__)
    picked=pages[index] if scores[index]>0 else None
    u=u2='';box=None
    vals=[dict(raw='',again='',review=True) for _ in job['rows']]
    if picked:
        image=picked['image']
        require(sha(image)==picked['hash'],'changed page')
        path=dest/(arm+'-'+job['doc']+('-negative' if job.get('negative') else '')+'.png')
        box=focus(Path(image),path)
        queries=[ask(r,job['col']) for r in job['rows']]
        direct=predict(model,[dict(image=image,q=q,size=1400) for q in queries+[unit(job['rows'][0],job['col'])]],bs=2)
        u=direct.pop().strip()
        again=predict(model,[dict(image=str(path),q=q,size=1400) for q in queries],bs=2)
        q=f"《{job['title']}》中{job['rows'][-1]}这一行的{job['col']}用什么计量单位？只抄原表单位，保留倍率。无单位写未知。"
        u2=predict(model,[dict(image=image,q=q,size=1152)])[0].strip()
        uncertain=u in ('','未知','无','空') or u!=u2
        vals=[dict(raw=a,again=b,review=uncertain or number(a) in (None,'空') or number(a)!=number(b)) for a,b in zip(direct,again,strict=True)]
    return dict(arm=arm,job=job,seconds=time.monotonic()-start,scores=scores,page=picked['page'] if picked else None,box=box,unit=u,second_unit=u2,values=vals)

def run_office(model,arm,split,dest):
    cards=read(D/split/'pages.json');traces=[]
    path=dest/(arm+'-office.json')
    if path.exists():traces=read(path)
    jobs=read(D/split/'jobs.json')
    require([t['job'] for t in traces]==jobs[:len(traces)],'job order')
    for job in jobs[len(traces):]:
        trace=single(model,arm,job,cards[job['doc']],dest)
        print('office',arm,job['doc'],trace['page'],flush=True)
        traces.append(trace);save(dest/(arm+'-office.json'),traces)
        torch.cuda.empty_cache()
