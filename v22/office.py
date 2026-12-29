"""Read only PDF page pixels and job text. No reference values or page hints."""
from pathlib import Path
import time,torch,cv2,numpy as np
from PIL import Image,ImageOps
from .model import prep,predict
from .core import ask,number,require,D,sha,read,save
@torch.inference_mode()
def rank(model,job,pages):
    proc,net=model;net.eval()
    tok=proc.tokenizer
    ids=[tok.encode(s,add_special_tokens=False) for s in ('是','否')]
    require(all(len(t)==1 for t in ids),'answer tokens')
    q=f"这张图片中是否有标题为《{job['title']}》的数据表，含{'、'.join(job['rows'])}这些项目？目录、正文提及和其他表格不算。只回答是或否。"
    scores=[]
    for i in range(0,len(pages),5):
        batch=[dict(image=p['image'],q=q,size=672) for p in pages[i:i+5]]
        inp=prep(proc,batch)
        logits=net(**inp,use_cache=False,logits_to_keep=1).logits[:,-1,:].float()
        scores+=(logits[:,ids[0][0]]-logits[:,ids[1][0]]).cpu().tolist()
    return scores
def focus(path,out):
    im=Image.open(path).convert('RGB')
    gray=np.array(im.convert('L'))
    ink=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,37,12)
    h,w=ink.shape
    lines=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,max(16,w//25)),np.uint8))
    vertical=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((max(16,h//25),1),np.uint8))
    contours,_=cv2.findContours(cv2.bitwise_or(lines,vertical),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    x,y,u,v=max((cv2.boundingRect(c) for c in contours),key=lambda b:b[2]*b[3],default=(0,0,0,0))
    if u*v<w*h*.13 or u<.48*w:
        box=(0,0,w,h)
    else:box=(max(x-18,0),max(y-80,0),min(w,x+u+18),min(h,y+v+18))
    out.parent.mkdir(exist_ok=True,parents=True)
    ImageOps.autocontrast(im.crop(box).convert('L'),cutoff=1).save(out)
    return box
def single(model,arm,job,card,dest):
    start=time.monotonic();pages=card['pages']
    scores=rank(model,job,pages)
    index=int(np.argmax(scores))
    picked=pages[index] if scores[index]>0 else None
    unit='';box=None;vals=[dict(raw='',again='',review=True) for _ in job['rows']]
    if picked:
        image=picked['image']
        require(sha(D/image)==picked['hash'],'page drift')
        focused=dest/(arm+'-'+job['doc']+('-negative' if job.get('negative') else '')+'.png')
        box=focus(D/image,focused)
        questions=[dict(image=image,q=ask(row,job['col']),size=1280) for row in job['rows']]
        unit_q=f"《{job['title']}》中{job['rows'][0]}这一行的{job['col']}用什么计量单位？只抄单位，例如元、万元、吨、mg/L。无单位写未知。"
        raw=predict(model,questions+[dict(image=image,q=unit_q,size=1280)],bs=1)
        unit=raw.pop().strip()
        again=predict(model,[dict(r,image=str(focused),size=1400) for r in questions],bs=1)
        vals=[dict(raw=a,again=b,review=number(a) in (None,'空') or number(a)!=number(b) or unit in ('','未知')) for a,b in zip(raw,again,strict=True)]
    return dict(arm=arm,job=job,seconds=time.monotonic()-start,scores=scores,page=picked['page'] if picked else None,box=box,unit=unit,values=vals)
def run_office(model,arm,split,dest):
    cards=read(D/split/'pages.json');traces=[]
    for job in read(D/split/'jobs.json'):
        trace=single(model,arm,job,cards[job['doc']],dest)
        print('office',arm,job['doc'],trace['page'],trace['unit'],flush=True)
        traces.append(trace);save(dest/(arm+'-office.json'),traces)
        torch.cuda.empty_cache()
