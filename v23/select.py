"""Select among trained checkpoints using development data only."""
from fractions import Fraction
import shutil,torch,sys
from .common import *
from .reader import measure,read_batch
from .net import setup,predict

def evaluate(gold,raw):
    groups={}
    for g in ['real','dense']:
        part=[(r,a,b) for r,a,b in zip(gold,raw['first'],raw['same'],strict=True) if (r['kind']=='dense')==(g=='dense')]
        before=[correct(a,r) for r,a,b in part]
        after=[correct(decision(b,a)[1],r) for r,a,b in part]
        groups[g]=dict(n=len(part),first=sum(before),same=sum(after),
                       fixed=sum(y and not x for x,y in zip(before,after)),
                       spoiled=sum(x and not y for x,y in zip(before,after)))
    return groups

def rank(row):
    groups=[row[k] for k in ('real','dense')]
    return (sum(Fraction(g['first']+g['same'],4*g['n']) for g in groups),
            -sum(g['spoiled'] for g in groups),-row['seen'])

def select(resume=False):
    require(not (D/'frozen.json').exists(),'frozen')
    folder=D/'selection_shared';folder.mkdir(exist_ok=True)
    if resume:
        state=read(D/'pause.json')
        require(all(sha(ROOT/p)==h for p,h in state['files'].items()),'resume inputs changed')
        prior=read(folder/'history.json')
        require(len(prior)==5,'expected five completed development passes')
    model=setup();net=model[1]
    gold=read(D/'dev/gold.json')
    history=[]
    for run,step in [('v22',0),('comparison',192),('full',192),('full',768),('full',1357)]:
        name=f'{run}_{step}'
        src=D/run/str(step)/'reader23' if step else PARENT
        cp=read(src.parent/'checkpoint.json') if step else dict(seen=0,step=0,hash=sha(src/'adapter_model.safetensors'))
        require(cp['hash']==sha(src/'adapter_model.safetensors'),'adapter drift')
        if step:
            net.load_adapter(str(src),adapter_name=name,is_trainable=False)
            net.set_adapter(name);net.eval()
        path=folder/(name+'.json')
        raw=read(path) if resume else measure(model,'dev',path)
        row=dict(run=run,**cp,**evaluate(gold,raw))
        row.update(score=float(rank(row)[0]))
        if resume:require(row==prior[len(history)],'development score drift')
        history.append(row);print(row,flush=True)
        if not resume:save(folder/'history.json',history)
    best=max(history[1:],key=rank)
    src=D/best['run']/str(best['step'])/'reader23'
    from .refine import refine
    refined,candidate=refine(model,src,best)
    raw=measure(model,'dev',folder/('refine_'+str(candidate['step'])+'.json'))
    candidate.update(evaluate(gold,raw))
    candidate.update(score=float(rank(candidate)[0]))
    history.append(candidate)
    save(folder/'history.json',history)
    print(candidate,flush=True)
    if rank(candidate)>rank(best):best,src=candidate,refined
    out=O/'adapter'
    shutil.copytree(src,out)
    net.load_adapter(str(out),adapter_name='reload23',is_trainable=False)
    net.set_adapter('reload23');net.eval()
    probe=read(D/'dev/input.json')[:12]
    actual=read_batch(model,[dict(r,image=str(D/r['image'])) for r in probe],960)
    ref=read(folder/(best['run']+'_'+str(best['step'])+'.json'))['first'][:12]
    require(actual==ref,'reload mismatch')
    result=dict(best=best,history=history,reload=len(ref),when=now(),
                settings=read(D/best['run']/'settings.json'),base=read(ROOT/'models/v3/manifest.json')['revision'])
    save(out/'run.json',result);save(D/'selection.json',result)
    print('selected',best)
if __name__=='__main__':select('--resume' in sys.argv)
