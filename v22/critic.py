"""Alternate adapter for the error question only. Never updates the reader."""
import random,time,torch,shutil
from .core import *
from .audit import decisions,audit_question
from .model import setup,loss
def data():
    rng=random.Random(22558)
    rows=[r for r in read(D/'retry1/used.json') if r['kind']!='v21_train' and not r.get('mode')]
    rng.shuffle(rows);data=[]
    for r in rows:
        options=[s for s in rows if s['image']==r['image'] and number(s['answer'])!=number(r['answer'])]
        if not options:continue
        options.sort(key=lambda s:sum([s['row']==r['row'],s['col']==r['col']]),reverse=True)
        for g,label in [(r['answer'],'否'),(options[0]['answer'],'是')]:
            data.append(dict(image=r['image'],q=audit_question(r['q'],g),answer=label,size=800))
        if len(data)==240:break
    rng.shuffle(data)
    return data
def main():
    start=time.monotonic()
    path=D/'critic';path.mkdir(exist_ok=False)
    rows=data();save(path/'train.json',rows)
    model=setup(O/'adapter',True);proc,net=model
    params=[p for p in net.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(params,lr=5e-5,weight_decay=.005)
    net.train();losses=[]
    for i in range(0,len(rows),4):
        opt.zero_grad(set_to_none=True)
        for x in range(i,i+4,2):
            v=loss(model,rows[x:x+2])/2
            v.backward();losses.append(float(v.detach())*2)
        torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
        opt.step()
        if i%32==0 or i+4==len(rows):
            torch.cuda.empty_cache()
            print(i+4,sum(losses[-16:])/len(losses[-16:]),time.monotonic()-start)
    net.save_pretrained(str(path/'epoch-1'),selected_adapters=['v22'],safe_serialization=True,save_embedding_layers=False)
    save(path/'loss.json',losses)
    dest=path/'epoch-1/v22'
    net.load_adapter(str(dest),adapter_name='judge',is_trainable=False);net.set_adapter('judge')
    dev=read(D/'dev/input.json')+read(D/'dev/extra_input.json')
    gold=read(D/'dev/gold.json')+read(D/'dev/extra.json')
    preds=read(D/'validation/v22.json')
    margins=decisions(model,dev,preds['first'])
    save(path/'dev.json',margins)
    flags=[v>0 for v in margins]
    errors=[not correct(a,r) for a,r in zip(preds['first'],gold,strict=True)]
    final=[correct(b if act else a,r) for a,b,act,r in zip(preds['first'],preds['second'],flags,gold,strict=True)]
    tp=sum(a and b for a,b in zip(errors,flags));fp=sum(flags)-tp
    use=tp/sum(errors)>fp/(len(errors)-sum(errors)) and sum(flags)<=len(errors)*.25 and sum(final)>=len(errors)-sum(errors)
    result=dict(ntrain=len(rows),lr=5e-5,reader=sha(O/'adapter/adapter_model.safetensors'),hash=sha(dest/'adapter_model.safetensors'),n=len(errors),errors=sum(errors),alerts=sum(flags),tp=tp,fp=fp,final=sum(final),selected=use,seconds=time.monotonic()-start,peak_gib=torch.cuda.max_memory_allocated()/2**30)
    if use:shutil.copytree(dest,O/'judge')
    print(result);save(path/'result.json',result)
if __name__=='__main__':main()
