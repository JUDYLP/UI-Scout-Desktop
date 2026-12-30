"""Train a candidate on actual model errors and matched keeps. No dev/holdout mining."""
import random,collections,time
import torch
from .common import *
from .net import train_loss
from .reader import read_batch

def mine(model,rng,dest):
    labels=read(D/'train/gold.json')
    verified=read(D/'train/hash.json')
    chosen=[r for r in labels if r['source'] in ('visual','v22_train')]
    chosen+=rng.sample([r for r in labels if r['source']=='synthetic'],384)
    chosen.sort(key=lambda r:r['image'])
    for r in chosen:
        p=(D/r['image']).resolve(strict=True)
        require(any(p.is_relative_to(ROOT/'training'/v/'train') for v in ('v23','v22')),'not train')
        require(sha(p)==verified[r['image']],'input drift')
    inp=[dict(image=str(D/r['image']),q=ask(r['row'],r['col'])) for r in chosen]
    first=read_batch(model,inp,960)
    cases=[dict(r,guess=a,ok=correct(a,r)) for r,a in zip(chosen,first,strict=True)]
    save(dest/'attempts.json',cases)
    buckets=collections.defaultdict(list)
    for dense in (False,True):
        part=[c for c in cases if (c['kind']=='dense')==dense]
        misses=[c for c in part if not c['ok']]
        hits=[c for c in part if c['ok']]
        for c in misses+rng.sample(hits,min(len(hits),len(misses))):
            q=ask(c['row'],c['col'])
            qa=buckets[c['image']]
            qa.append(dict(q=revise(q,c['guess']),answer='留' if c['ok'] else '改'+c['answer']))
            if not c['ok']:qa.append(dict(q=q,answer=c['answer']))
    packs=[]
    for image,qa in buckets.items():
        rng.shuffle(qa)
        for i in range(0,len(qa),8):packs.append(dict(image=image,qa=qa[i:i+8]))
    rng.shuffle(packs)
    save(dest/'packs.json',packs)
    info=dict(attempted=len(cases),mistakes=sum(not c['ok'] for c in cases),
              packs=len(packs),samples=sum(len(p['qa']) for p in packs))
    print('self errors',info,flush=True)
    return packs,info

def refine(model,src,parent):
    dest=D/'refine';dest.mkdir(exist_ok=True)
    require(not any(dest.iterdir()),'refine output already exists')
    start=time.monotonic()
    rng=random.Random(SEED+1)
    torch.manual_seed(SEED+1)
    net=model[1]
    net.load_adapter(str(src),adapter_name='repair23',is_trainable=True)
    net.set_adapter('repair23')
    for name,p in net.named_parameters():
        p.requires_grad_('.repair23.' in name and 'lora_' in name and 'visual' not in name)
    packs,info=mine(model,rng,dest)
    require(len(packs)>0,'no errors for training')
    return update(model,src,parent,dest,packs,info,start,'refine',1.5e-5)

def update(model,src,parent,dest,packs,info,start,run,lr):
    net=model[1]
    params=[p for p in net.parameters() if p.requires_grad]
    settings=dict(parent=parent['hash'],parent_run=parent['run'],parent_step=parent['step'],
                  seed=SEED+1,lr=lr,params=sum(p.numel() for p in params),rank=read(src/'adapter_config.json')['r'],
                  data=sha(dest/'packs.json'),**info)
    save(dest/'settings.json',settings)
    opt=torch.optim.AdamW(params,lr=settings['lr'],weight_decay=.005)
    net.train()
    for i in range(0,len(packs),2):
        if i%16==0:torch.cuda.empty_cache()
        opt.zero_grad(set_to_none=True)
        group=packs[i:i+2]
        for pack in group:
            loss=train_loss(model,pack,960)
            (loss/len(group)).backward()
        if i==0:require(all((p.grad is not None)==p.requires_grad for p in net.parameters()),'gradient leak')
        torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
        opt.step()
        if i%16==0:print(run,i,len(packs),float(loss.detach()),flush=True)
    cp=dest/str(len(packs))
    net.save_pretrained(str(cp),selected_adapters=['repair23'],safe_serialization=True,save_embedding_layers=False)
    snapshot=cp/'repair23'
    row=dict(run=run,step=len(packs),seen=parent['seen']+info['samples'],hash=sha(snapshot/'adapter_model.safetensors'))
    save(cp/'checkpoint.json',row)
    save(dest/'done.json',dict(seconds=time.monotonic()-start,when=now()))
    net.eval();torch.cuda.empty_cache()
    return snapshot,row
