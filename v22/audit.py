"""Pixel-only model decision. A positive margin chooses to reopen an answer."""
import torch
from .model import prep
from .core import require
def audit_question(q,g):
    label=q.split('先找')[0]
    return label+f'初读结果「{g}」。请看原图判断，初读是否读错了数字或行列，需要更改？错了回答是，正确回答否。只答是或否。'
@torch.inference_mode()
def decisions(model,items,guesses,bs=4):
    proc,net=model;net.eval();tok=proc.tokenizer
    ids=[tok.encode(s,add_special_tokens=False) for s in ['是','否']]
    require(all(len(t)==1 for t in ids),'audit tokens')
    tasks=[]
    for item,g in zip(items,guesses,strict=True):
        tasks.append(dict(item,q=audit_question(item['q'],g)))
    margins=[]
    for i in range(0,len(items),bs):
        inp=prep(proc,tasks[i:i+bs])
        logits=net(**inp,use_cache=False,logits_to_keep=1).logits[:,-1].float()
        margins.extend((logits[:,ids[0][0]]-logits[:,ids[1][0]]).cpu().tolist())
    return margins
