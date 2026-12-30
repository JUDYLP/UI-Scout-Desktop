"""Pixel-only greedy read and independent second turn starting from first output."""
import time
import torch
from .shared import shared
from .common import D,read,revise,review_prompt,require,save

def read_batch(model,rows,size):
    result=[]
    for i in range(0,len(rows),24):
        torch.cuda.empty_cache()
        result.extend(shared(model,rows[i:i+24],size))
    return result

def measure(model,split,path,high=False):
    t=time.monotonic()
    data=read(D/split/'input.json')
    require(all(set(r)=={'image','q'} for r in data),'unexpected metadata')
    rows=[dict(image=str(D/r['image']),q=r['q']) for r in data]
    resume=split=='blind' and path.exists()
    raw=read(path) if resume else {}
    def run(tag,questions,size):
        partial=raw.setdefault(tag,[])
        require(len(partial)<=len(questions),'invalid offset')
        for i in range(len(partial),len(questions),24):
            partial.extend(read_batch(model,questions[i:i+24],size))
            tmp=path.with_suffix('.part')
            save(tmp,raw)
            tmp.replace(path)
            if high:print(path.name,tag,len(partial),'/',len(questions),flush=True)
        print(path.name,tag,len(questions),round(time.monotonic()-t,1),flush=True)

    run('first',rows,960)
    prompt=review_prompt() if split=='blind' else revise
    check=[dict(r,q=prompt(r['q'],guess)) for r,guess in zip(rows,raw['first'],strict=True)]
    run('same',check,960)
    if high:
        run('high_direct',rows,1400)
        run('high_check',check,1400)
    if resume:return raw
    raw['seconds']=time.monotonic()-t
    save(path,raw)
    return raw
