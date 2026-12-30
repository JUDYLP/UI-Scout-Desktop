"""Greedy page decoding with one visual prefix. Text is isolated across queries."""
import time
import torch
from .common import *
from .net import prep,setup,predict

@torch.inference_mode()
def page(model,rows,size):
    proc,net=model
    net.eval()
    tok=proc.tokenizer
    require(len({r['image'] for r in rows})==1,'mixed images')
    data=prep(proc,[dict(rows[0],size=size)])
    pos,_=net.get_base_model().model.get_rope_index(data.input_ids,data.mm_token_type_ids,image_grid_thw=data.image_grid_thw,attention_mask=data.attention_mask)
    ids=data.input_ids[0].tolist()
    cut=ids.index(tok.convert_tokens_to_ids('<|vision_end|>'))+1
    start=int(pos[:,:,cut].min())
    tokens=ids[:cut];seg=[0]*cut;ends=[];positions=[];next_pos=[]
    for i,row in enumerate(rows,1):
        chat=proc.apply_chat_template([dict(role='user',content=[dict(type='image'),dict(type='text',text=row['q'])])],tokenize=False,add_generation_prompt=True)
        tail=tok.encode(chat.split('<|vision_end|>',1)[1],add_special_tokens=False)
        if i==1:require(tail==ids[cut:],'tokenization')
        tokens.extend(tail);seg.extend([i]*len(tail))
        ends.append(len(tokens)-1)
        positions.extend(range(start,start+len(tail)))
        next_pos.append(start+len(tail))
    def tensor(x):return torch.tensor(x,device='cuda')
    data['position_ids']=torch.cat([pos[:,:,:cut],tensor(positions).view(1,1,-1).expand(3,1,-1)],2)
    data['input_ids']=tensor(tokens)[None,:]
    data['mm_token_type_ids']=torch.cat([data.mm_token_type_ids[:,:cut],data.mm_token_type_ids.new_zeros((1,len(positions)))],1)
    groups=tensor(seg)
    data['attention_mask']=((groups[:,None]==groups[None,:])|(groups[None,:]==0)).tril()[None,None]
    result=net(**data,use_cache=True,logits_to_keep=tensor(ends))
    stop=tensor(net.generation_config.eos_token_id).flatten()
    done=torch.zeros(len(rows),dtype=torch.bool,device='cuda')
    output=[]
    idx=tensor(list(range(1,len(rows)+1)))
    base=tensor(next_pos).view(1,1,-1)
    for i in range(16):
        token=result.logits[0].argmax(-1)
        token=torch.where(done,stop[0],token)
        output.append(token)
        done|=(token[:,None]==stop).any(-1)
        if done.all() or i==15:break
        groups=torch.cat([groups,idx])
        mask=((idx[:,None]==groups[None,:])|(groups[None,:]==0))[None,None]
        result=net(input_ids=token[None,:],position_ids=(base+i).expand(3,1,-1),
                   attention_mask=mask,use_cache=True,cache=result.cache)
    return tok.batch_decode(torch.stack(output,dim=1),skip_special_tokens=True)

def shared(model,rows,size):
    values=[]
    i=0
    while i<len(rows):
        k=i+1
        while k<len(rows) and k-i<12 and rows[i]['image']==rows[k]['image']:k+=1
        values.extend(page(model,rows[i:k],size))
        i=k
    return values

def test():
    model=setup()
    ref=read(D/'selection/v22_0.json')
    rows=[dict(r,image=str(D/r['image'])) for r in read(D/'dev/input.json')[:12]]
    start=time.monotonic()
    first=page(model,rows,960)
    seconds=time.monotonic()-start
    other=page(model,[dict(rows[0],q=revise(rows[0]['q'],'99999'))]+rows[1:],960)
    second=page(model,[dict(r,q=revise(r['q'],x)) for r,x in zip(rows,ref['first'])],960)
    stats=dict(seconds=seconds,n=len(rows),first=sum(a==b for a,b in zip(first,ref['first'])),
               same=sum(a==b for a,b in zip(second,ref['same'])),sibling_changes=sum(a!=b for a,b in zip(first[1:],other[1:])))
    print(stats)
    save(D/'pilot/shared.json',dict(stats,values=first,second=second))
    require(stats['sibling_changes']==0 and stats['first']>=11 and stats['same']>=11,'shared decoding drift')
if __name__=='__main__':test()
