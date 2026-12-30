"""Development-only comparison of three review instructions for the selected weights."""
from v22.core import check
from .common import *
from .net import setup
from .reader import read_batch
from .select import evaluate,rank

def reread(q,guess):
    return f'前一次读到「{guess}」，可能有错。请根据图片重新定位，直接写最终读数。'+q

def probe():
    require(not (D/'frozen.json').exists(),'frozen')
    model=setup(O/'adapter')
    trial=D/'review_probe';trial.mkdir(exist_ok=False)
    sel=read(D/'selection.json')['best']
    gold=read(D/'dev/gold.json')
    batch=read(D/'dev/input.json')
    raw=read(D/'selection_shared'/(sel['run']+'_'+str(sel['step'])+'.json'))
    first=raw['first']
    log=[]
    for name,prompt in [('trained',None),('numeric',check),('locate',reread)]:
        if prompt:
            rows=[dict(image=str(D/r['image']),q=prompt(r['q'],a)) for r,a in zip(batch,first,strict=True)]
            second=read_batch(model,rows,960)
        else:second=raw['same']
        out=dict(first=first,same=second)
        save(trial/(name+'.json'),out)
        item=dict(name=name,seen=sel['seen'],**evaluate(gold,out))
        item.update(score=float(rank(item)[0]),kept=sum(decision(b,a)[0]=='keep' for a,b in zip(first,second)))
        print(item,flush=True)
        log.append(item);save(trial/'history.json',log)
    save(trial/'best.json',max(log,key=rank))
if __name__=='__main__':probe()
