"""Paired training ablation: always write the verified value, including on correct guesses."""
import shutil,time,torch
from v22.core import check
from .common import *
from .net import setup
from .reader import read_batch
from .select import evaluate,rank
from .refine import update

def run():
    require(not (D/'frozen.json').exists(),'frozen')
    dest=D/'numeric';dest.mkdir(exist_ok=False)
    start=time.monotonic()
    sel=read(D/'selection.json')
    settings=read(D/'refine/settings.json')
    parent=next(r for r in sel['history'] if r['hash']==settings['parent'])
    src=D/parent['run']/str(parent['step'])/'reader23'
    require(sha(src/'adapter_model.safetensors')==parent['hash'],'parent')
    train=read(D/'train/hash.json')
    lookup={}
    for r in read(D/'refine/attempts.json'):
        require(r['image'] in train and r['source'] in ('visual','synthetic','v22_train'),'split')
        q=ask(r['row'],r['col'])
        lookup[r['image'],revise(q,r['guess'])]=dict(q=check(q,r['guess']),answer=r['answer'])
    require(sha(D/'refine/packs.json')==settings['data'],'unpaired data')
    packs=read(D/'refine/packs.json')
    for p in packs:
        require(sha(D/p['image'])==train[p['image']],'drift')
        p['qa']=[lookup.get((p['image'],q['q']),q) for q in p['qa']]
    require(sum('上次初读' in q['q'] for p in packs for q in p['qa'])==settings['mistakes']*2,'review count')
    save(dest/'packs.json',packs)
    model=setup(src);net=model[1]
    torch.manual_seed(SEED+1)
    net.load_adapter(str(src),adapter_name='repair23',is_trainable=True)
    net.set_adapter('repair23')
    for name,p in net.named_parameters():
        p.requires_grad_('.repair23.' in name and 'lora_' in name and 'visual' not in name)
    info={k:settings[k] for k in ('attempted','mistakes','packs','samples')}
    snapshot,candidate=update(model,src,parent,dest,packs,info,start,'numeric',settings['lr'])
    rows=[dict(r,image=str(D/r['image'])) for r in read(D/'dev/input.json')]
    first=read_batch(model,rows,960)
    second=read_batch(model,[dict(r,q=check(r['q'],a)) for r,a in zip(rows,first,strict=True)],960)
    raw=dict(first=first,same=second)
    save(dest/'dev.json',raw)
    candidate.update(evaluate(read(D/'dev/gold.json'),raw))
    candidate['score']=float(rank(candidate)[0])
    sel['history'].append(candidate)
    print(candidate)
    if rank(candidate)>rank(sel['best']):
        net.load_adapter(str(snapshot),adapter_name='numeric_reload')
        net.set_adapter('numeric_reload');net.eval()
        require(read_batch(model,rows[:12],960)==first[:12],'reload mismatch')
        shutil.copytree(O/'adapter',dest/'previous')
        shutil.copytree(snapshot,O/'adapter',dirs_exist_ok=True)
        sel.update(best=candidate,reload=12,settings=read(dest/'settings.json'))
    sel.update(when=now(),review='numeric' if sel['best']['run']=='numeric' else 'trained')
    save(O/'adapter/run.json',sel);save(D/'selection.json',sel)
    print('selected',sel['best'])
if __name__=='__main__':run()
