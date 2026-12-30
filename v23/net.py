"""Local-only LoRA continuation. Independent queries share one image prefix in training."""
import os,random,sys,math,time,json
from pathlib import Path
import torch,backend
from safetensors.torch import load_file,save_file
from v22.model import prep,predict
from .common import *

def expand(src,dest):
    cfg=read(src/'adapter_config.json')
    assert cfg['r']==8 and cfg['lora_alpha']==16
    cfg.update(r=16,lora_alpha=32)
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/'adapter_config.json',cfg)
    weights=load_file(src/'adapter_model.safetensors')
    for k,t in list(weights.items()):
        if 'lora_A' in k:
            other=torch.empty_like(t)
            torch.nn.init.kaiming_uniform_(other,a=math.sqrt(5))
            weights[k]=torch.cat([t,other],0)
        elif 'lora_B' in k:weights[k]=torch.cat([t,torch.zeros_like(t)],1)
        else:raise ValueError(k)
    save_file(weights,dest/'adapter_model.safetensors',metadata={'format':'pt'})

def setup(src=PARENT,training=False):
    torch.manual_seed(SEED)
    os.environ['SCOUT_V31']='0'
    require(torch.cuda.is_available(),'CUDA required')
    proc,net=backend.large('v3')
    proc.tokenizer.padding_side='left'
    net.load_adapter(str(src),adapter_name='reader23',is_trainable=training)
    net.set_adapter('reader23')
    for name,p in net.named_parameters():
        p.requires_grad_(training and '.reader23.' in name and 'lora_' in name and 'visual' not in name)
    net.eval()
    return proc,net

def packed(model,image,qa,size):
    """One image, reset position indices for each question; no attention to siblings."""
    proc,net=model
    tok=proc.tokenizer
    data=prep(proc,[dict(image=str(image),q=qa[0]['q'],size=size)])
    ids=data.input_ids[0].tolist()
    end=tok.convert_tokens_to_ids('<|vision_end|>')
    cut=ids.index(end)+1
    pos,_=net.get_base_model().model.get_rope_index(data.input_ids,data.mm_token_type_ids,image_grid_thw=data.image_grid_thw,attention_mask=data.attention_mask)
    start=int(pos[:,:,cut].min())
    full=ids[:cut];seg=[0]*cut;positions=[];labels=[];selected=[]
    for n,r in enumerate(qa,1):
        chat=proc.apply_chat_template([dict(role='user',content=[dict(type='image'),dict(type='text',text=r['q'])])],tokenize=False,add_generation_prompt=True)
        tail=tok.encode(chat.split('<|vision_end|>',1)[1],add_special_tokens=False)
        if n==1:require(tail==ids[cut:],'chat tokenization mismatch')
        answer=tok.encode(r['answer']+tok.eos_token,add_special_tokens=False)
        selected.extend(range(len(full)+len(tail)-1,len(full)+len(tail)-1+len(answer)))
        labels.extend(answer)
        length=len(tail)+len(answer)
        full.extend(tail+answer)
        seg.extend([n]*length);positions.extend(range(start,start+length))
    dev='cuda'
    data['position_ids']=torch.cat([pos[:,:,:cut],torch.tensor(positions,device=dev).view(1,1,-1).expand(3,1,-1)],2)
    data['input_ids']=torch.tensor([full],device=dev)
    data['mm_token_type_ids']=torch.cat([data.mm_token_type_ids[:,:cut],data.mm_token_type_ids.new_zeros((1,len(positions)))],1)
    group=torch.tensor(seg,device=dev)
    allowed=((group[:,None]==group[None,:])|(group[None,:]==0)).tril()
    data['attention_mask']=allowed[None,None]
    data['logits_to_keep']=torch.tensor(selected,device=dev)
    return data,torch.tensor(labels,device=dev)
def train_loss(model,pack,size):
    inp,answer=packed(model,D/pack['image'],pack['qa'],size)
    logits=model[1](**inp,use_cache=False).logits[0].float()
    return torch.nn.functional.cross_entropy(logits,answer)
def pilot():
    folder=D/'pilot';folder.mkdir(exist_ok=True)
    torch.manual_seed(SEED)
    if not (D/'rank16').exists():expand(PARENT,D/'rank16')
    model=setup(D/'rank16',True);proc,net=model
    old=read(ROOT/'training/v22/train/gold.json')[:6]
    qa=[dict(q=r['q'],answer=r['answer']) for r in old]
    image=ROOT/'training/v22'/old[0]['image']
    with torch.no_grad():
        data,labels=packed(model,image,qa,800)
        x=net(**data,use_cache=False).logits[0].float()
        alt=[dict(r,answer='99999') if j==0 else r for j,r in enumerate(qa)]
        d2,l2=packed(model,image,alt,800)
        y=net(**d2,use_cache=False).logits[0].float()
        m=len(labels)-len(proc.tokenizer.encode(qa[0]['answer']+proc.tokenizer.eos_token,add_special_tokens=False))
        delta=(x[-m:]-y[-m:]).abs().max().item()
        diff=int((x[-m:].argmax(-1)!=y[-m:].argmax(-1)).sum())
        plain=prep(proc,[dict(q=qa[0]['q'],image=str(image),size=800)])
        z=net(**plain,use_cache=False,logits_to_keep=1).logits[0,-1].float()
        res=dict(mask=list(data['attention_mask'].shape),sibling_max_delta=delta,sibling_argmax_changes=diff,normal_top_match=bool(x[0].argmax()==z.argmax()),normal_max_delta=float((x[0]-z).abs().max()))
        print(res);save(folder/'mask.json',res)
        require(diff==0 and res['normal_top_match'] and delta<1,'packing isolation')
    net.train()
    for i in range(4):
        t=time.monotonic();net.zero_grad(set_to_none=True)
        loss=train_loss(model,dict(image=str(image),qa=qa+qa[:2]),896)
        loss.backward()
        require(all((p.grad is not None)==p.requires_grad for p in net.parameters()),'bad gradients')
        print(i,float(loss.detach()),time.monotonic()-t,torch.cuda.max_memory_allocated()/2**30)
if __name__=='__main__':pilot()
