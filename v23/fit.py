from .net import *
def train(name,rank,limit):
    start=time.monotonic()
    dest=D/name;dest.mkdir(exist_ok=False)
    rng=random.Random(SEED)
    packs=read(D/'train/packs.json')[:limit]
    hashes=read(D/'train/hash.json')
    require(all(sha(D/x)==h for x,h in hashes.items()),'training data drift')
    dev=read(D/'dev/hash.json')
    require(not set(hashes.values())&set(dev.values()),'overlap')
    for p in packs:
        im=(D/p['image']).resolve(strict=True)
        require(p['image'] in hashes and any(im.is_relative_to(ROOT/'training'/v/'train') for v in ('v23','v22','v21')),'split')
    require(sha(PARENT/'adapter_model.safetensors')==read(PARENT/'run.json')['best']['hash'],'parent mismatch')
    src=D/'rank16' if rank==16 else PARENT
    if not src.exists():
        torch.manual_seed(SEED);expand(PARENT,src)
    model=setup(src,True);proc,net=model
    params=[p for p in net.parameters() if p.requires_grad]
    num=sum(p.numel() for p in params)
    require(num==1605632*rank//8,'trainable count')
    opt=torch.optim.AdamW(params,lr=2e-5,weight_decay=.005)
    settings=dict(when=now(),seed=SEED,rank=rank,params=num,packs=len(packs),samples=sum(len(p['qa']) for p in packs),parent=sha(PARENT/'adapter_model.safetensors'),init=sha(src/'adapter_model.safetensors'),data=sha(D/'train/packs.json'),gpu=torch.cuda.get_device_name(),torch=str(torch.__version__),lr=2e-5,accumulation=2)
    print(settings);save(dest/'settings.json',settings)
    net.train();seen=0;losses=[]
    for i in range(0,len(packs),2):
        if i%48==0:torch.cuda.empty_cache()
        opt.zero_grad(set_to_none=True)
        group=packs[i:i+2]
        for p in group:
            size=rng.choice([800,896,960])
            loss=train_loss(model,p,size)
            (loss/len(group)).backward()
            losses.append(float(loss.detach()));seen+=len(p['qa'])
        if i==0:
            require(all((p.grad is not None)==p.requires_grad for p in net.parameters()),'bad gradients')
        torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
        opt.step()
        step=i+len(group)
        if i==0 or step%32==0 or step==len(packs):
            rec=dict(step=step,samples=seen,loss=round(sum(losses[-32:])/len(losses[-32:]),4),sec=round(time.monotonic()-start,1),peak=round(torch.cuda.max_memory_allocated()/2**30,2))
            print(rec)
            with (dest/'train.jsonl').open('a') as f:f.write(json.dumps(rec)+'\n')
        if step in (192,768,len(packs)):
            cp=dest/str(step)
            net.save_pretrained(str(cp),selected_adapters=['reader23'],safe_serialization=True,save_embedding_layers=False)
            save(cp/'checkpoint.json',dict(step=step,seen=seen,hash=sha(cp/'reader23/adapter_model.safetensors')))
    save(dest/'done.json',dict(when=now(),seconds=time.monotonic()-start,peak=torch.cuda.max_memory_allocated()/2**30,seen=seen))
if __name__=='__main__':train(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
