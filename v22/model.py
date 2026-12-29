"""Offline continuation of v21. No PDF access in prediction."""
import os,contextlib,random,time,json,sys,math
from PIL import Image
from .core import *
import torch,backend

SEED=221107
def setup(adapter=PARENT,training=False):
    os.environ['SCOUT_V31']='0'
    torch.manual_seed(SEED)
    require(torch.cuda.is_available(),'CUDA unavailable')
    proc,net=backend.large('v3')
    proc.tokenizer.padding_side='left'
    net.load_adapter(str(adapter),adapter_name='v22',is_trainable=training)
    net.set_adapter('v22')
    for name,p in net.named_parameters():
        p.requires_grad_(training and '.v22.' in name and 'lora_' in name and 'visual' not in name)
    net.eval()
    return proc,net
def prep(proc,batch):
    texts=[];images=[]
    for r in batch:
        with Image.open(D/r['image']) as im:
            im.thumbnail((r.get('size',960),)*2,Image.Resampling.LANCZOS)
            images.append(im.convert('RGB'))
        texts.append(proc.apply_chat_template([dict(role='user',content=[dict(type='image'),dict(type='text',text=r['q'])])],tokenize=False,add_generation_prompt=True))
    return proc(images=images,text=texts,padding=True,return_tensors='pt').to('cuda')
@torch.inference_mode()
def predict(model,rows,base=False,bs=2,limit=16):
    proc,net=model;net.eval();outs=[];tok=proc.tokenizer
    with net.disable_adapter() if base else contextlib.nullcontext():
        for i in range(0,len(rows),bs):
            inp=prep(proc,rows[i:i+bs])
            gen=net.generate(**inp,max_new_tokens=limit,do_sample=False,use_cache=True,pad_token_id=tok.pad_token_id)
            outs+=tok.batch_decode(gen[:,inp.input_ids.shape[1]:],skip_special_tokens=True)
    return outs
def both(model,rows,base=False):
    start=time.monotonic()
    first=predict(model,rows,base)
    second=predict(model,[dict(r,q=check(r['q'],g)) for r,g in zip(rows,first,strict=True)],base)
    return dict(first=first,second=second,seconds=time.monotonic()-start)
def stats(gold,raw):
    return {s:sum(correct(p,r) for p,r in zip(raw[s],gold,strict=True)) for s in ['first','second']}
def loss(model,batch):
    proc,net=model;tok=proc.tokenizer;inp=prep(proc,batch)
    ans=[tok.encode(r['answer']+tok.eos_token,add_special_tokens=False) for r in batch]
    m=max(map(len,ans))
    target=torch.tensor([a+[-100]*(m-len(a)) for a in ans],device='cuda')
    inp['input_ids']=torch.cat([inp.input_ids,target.masked_fill(target==-100,tok.pad_token_id)],1)
    inp['attention_mask']=torch.cat([inp.attention_mask,(target!=-100).long()],1)
    if 'mm_token_type_ids' in inp:
        inp['mm_token_type_ids']=torch.cat([inp.mm_token_type_ids,torch.zeros_like(target)],1)
    logits=net(**inp,use_cache=False,logits_to_keep=m+1).logits[:,:-1].float()
    return torch.nn.functional.cross_entropy(logits.flatten(0,1),target.flatten())
def train(name,epochs,lr,bs):
    folder=D/name;folder.mkdir(exist_ok=False)
    start=time.monotonic();rng=random.Random(SEED)
    dev=read(D/'dev/input.json');gold=read(D/'dev/gold.json')
    data=read(D/'train/samples.json')
    if name.startswith('retry'):
        dev+=read(D/'dev/extra_input.json')
        gold+=read(D/'dev/extra.json')
        data+=read(D/'train/extra.json')
        save(folder/'used.json',data)
    old=read(ROOT/'training/v21/frozen.json')
    require(sha(PARENT/'adapter_model.safetensors')==old['weights'],'parent changed')
    for r in data:
        require(r['image'].startswith(('train/','../v21/train/ready/')),'split violation')
    model=setup(training=True);proc,net=model
    params=[p for p in net.parameters() if p.requires_grad]
    count=sum(p.numel() for p in params)
    require(count==1605632,'unexpected trainable count')
    opt=torch.optim.AdamW(params,lr=lr,weight_decay=.005)
    if name=='pilot':data=rng.sample(data,32)
    settings=dict(seed=SEED,parent=old['weights'],ntrain=len(data),ndev=len(dev),epochs=epochs,microbatch=bs,accumulation=4//bs,lr=lr,rank=8,parameters=count,base=read(ROOT/'models/v3/manifest.json')['revision'],torch=str(torch.__version__),gpu=torch.cuda.get_device_name(),started=now(),data=sha(D/'train/samples.json'))
    save(folder/'settings.json',settings);print(settings)
    history=[];best=(-1,-1)
    if name!='pilot' and not name.startswith('retry'):
        for base in [False,True]:
            raw=both(model,dev,base)
            arm='base' if base else 'v21'
            save(folder/(arm+'.json'),raw)
            print(arm,stats(gold,raw))
    for epoch in range(1,epochs+1):
        torch.cuda.empty_cache()
        net.train();rng.shuffle(data);losses=[]
        for i in range(0,len(data),4):
            group=data[i:i+4]
            if i%64==0:torch.cuda.empty_cache()
            for r in group:
                r['size']=800 if r['kind']=='sim' else 928
            micro=1 if any(r['kind'] not in ('sim','v21_train') for r in group) else bs
            opt.zero_grad(set_to_none=True)
            for j in range(0,len(group),micro):
                value=loss(model,group[j:j+micro])/math.ceil(len(group)/micro)
                value.backward()
                losses.append(float(value.detach())*math.ceil(len(group)/micro))
            if i==0:
                require(all((p.grad is not None)==p.requires_grad for p in net.parameters()),'gradient leak')
            torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
            opt.step()
            if i%40==0 or i+4>=len(data):
                record=dict(epoch=epoch,count=i+len(group),loss=round(sum(losses[-20:])/len(losses[-20:]),4),seconds=round(time.monotonic()-start,1),peak_gib=round(torch.cuda.max_memory_allocated()/2**30,2))
                print(record)
                with (folder/'loss.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
        checkpoint=folder/f'epoch-{epoch}'
        net.save_pretrained(str(checkpoint),selected_adapters=['v22'],safe_serialization=True,save_embedding_layers=False)
        path=checkpoint/'v22'
        if name=='pilot':
            before=predict(model,dev[:6])
            net.load_adapter(str(path),adapter_name='probe');net.set_adapter('probe')
            after=predict(model,dev[:6])
            save(folder/'reload.json',dict(before=before,after=after))
            require(before==after,'reload mismatch')
            break
        torch.cuda.empty_cache()
        raw=both(model,dev);save(folder/f'dev{epoch}.json',raw)
        score=stats(gold,raw)
        record=dict(epoch=epoch,path=str(path.relative_to(D)),hash=sha(path/'adapter_model.safetensors'),**score)
        history.append(record);save(folder/'history.json',history);print(record)
        if (score['first'],score['second'])>best:
            best=score['first'],score['second']
            save(folder/'best.json',record)
    save(folder/'done.json',dict(finished=now(),seconds=time.monotonic()-start,peak_gib=torch.cuda.max_memory_allocated()/2**30))
if __name__=='__main__':train(sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]))
