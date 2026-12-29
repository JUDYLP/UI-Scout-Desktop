"""Blind inference. Only unlabeled manifests are loaded."""
import time,sys,torch
from .core import *
from .model import setup,predict,both,check
from .office import run_office
from .audit import decisions
from v21.model import infer
def load_pair():
    proc,net=setup(O/'adapter')
    net.load_adapter(str(PARENT),adapter_name='parent22',is_trainable=False)
    return proc,net
def task(model,rows,arm,dest,bs=4):
    start=time.monotonic()
    path=dest/(arm+'.json')
    state=dict(first=[],second=[])
    if path.exists():state=read(path)
    offset=len(state['first'])
    require(offset==len(state['second']),'partial chunk')
    for i in range(offset,len(rows),24):
        part=rows[i:i+24]
        first=predict(model,part,arm=='base',bs=bs)
        second=predict(model,[dict(r,q=check(r['q'],g)) for r,g in zip(part,first,strict=True)],arm=='base',bs=bs)
        state['first']+=first;state['second']+=second
        state['seconds']=time.monotonic()-start
        save(path,state)
        print(arm,len(state['first']),round(state['seconds'],2))
        torch.cuda.empty_cache()
def run(split,name):
    dest=D/name
    if split=='blind':
        from .lock import verify
        verify()
    dest.mkdir(exist_ok=False)
    model=load_pair();proc,net=model
    rows=read(D/split/'input.json')+read(D/split/'extra_input.json')
    for arm in ('v22','v21','base'):
        net.set_adapter('parent22' if arm=='v21' else 'v22')
        net.eval()
        if split=='dev' and arm=='v22':
            fresh=both(model,rows)
            save(dest/'reload.json',fresh)
            ref=read(D/'retry1/dev1.json')
            require(all(ref[x]==fresh[x] for x in ('first','second')),'reload drift')
        task(model,rows,arm,dest)
        if arm!='base':
            raw=read(dest/(arm+'.json'))
            if arm=='v22' and split=='blind' and read(D/'critic/result.json')['selected']:
                net.load_adapter(str(O/'judge'),adapter_name='judge',is_trainable=False)
                net.set_adapter('judge')
            margins=decisions(model,rows,raw['first'])
            net.set_adapter('parent22' if arm=='v21' else 'v22')
            net.eval()
            save(dest/(arm+'-decisions.json'),margins)
            if arm=='v22' and split=='blind' and not read(D/'critic/result.json')['selected']:
                net.load_adapter(str(D/'critic/epoch-1/v22'),adapter_name='shadow',is_trainable=False)
                net.set_adapter('shadow')
                save(dest/'shadow.json',decisions(model,rows,raw['first']))
                net.set_adapter('v22');net.eval()
            run_office(model,arm,split,dest)
        if arm=='v22' and split=='blind':
            old=ROOT/'training/v21'
            guesses=infer(model,old/'blind/ready',read(old/'questions.json'))
            save(dest/'regression.json',guesses)
    save(dest/'seal.json',{p.name:sha(p) for p in dest.iterdir() if p.is_file()})
if __name__=='__main__':run(*sys.argv[1:])

