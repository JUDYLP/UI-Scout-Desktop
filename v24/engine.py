from .core import *
import time,torch,traceback,random,gc
from PIL import Image,ImageDraw,ImageFont
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from peft import PeftModel
CAPS={'A':960,'B':1920,'C':960,'D':960,'E':960,'same':960,'high':1920,'mid':1400}
COMMON='Locate the requested GUI element. Return only its center as [x, y], each integer normalized from 0 to 1000 relative to the last image. Request: '
def dev():
    p=D/'dev.png'
    im=Image.new('RGB',(3456,2160),'#eeeef5')
    d=ImageDraw.Draw(im)
    font=ImageFont.truetype(os.getenv('SCOUT_FONT','C:/Windows/Fonts/msyh.ttc' if os.name=='nt' else 'DejaVuSans.ttf'),42)
    for i,s in enumerate(['File 文件','Insert 插入','Save 保存','Export 导出','View 视图','Tools 工具','Exit 退出']):
        x=70+i*475
        d.rounded_rectangle((x,60,x+375,170),16,'#ffffff','#aaaabd',3)
        d.text((x+30,84),s,font=font,fill='#12335a')
    d.rectangle((220,310,3236,1990),'white')
    d.text((290,430),'Annual report   /   年报',font=font,fill='#17295b')
    im.save(p)
    return im
class Engine:
    def __init__(self,name):
        random.seed(SEED)
        torch.manual_seed(SEED)
        self.name=name
        path,adapter=MODELS[name]
        self.sys=system(name)
        self.proc=AutoProcessor.from_pretrained(str(path),local_files_only=True)
        self.proc.tokenizer.padding_side='left'
        self.model=Qwen3VLForConditionalGeneration.from_pretrained(str(path),local_files_only=True,use_kernels=False,device_map={'':0},dtype=torch.bfloat16,use_safetensors=True)
        if adapter:self.model=PeftModel.from_pretrained(self.model,str(adapter),is_trainable=False,local_files_only=True)
        self.model.eval()
    @torch.inference_mode()
    def predict(self,im,q,arm,first=None):
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        started=time.perf_counter()
        views=[]
        frames=[]
        full=[0,0,*im.size]
        local=arm in ('C','D','E')
        ref=arm in ('same','high','E')
        native=arm=='native'
        if (local or ref) and not first['point']:
            return dict(status='no_initial',raw='',point=None,confidence=None,ms=0,peak=0,views=[],tokens=0)
        boxes=[full]
        if local:
            crop=crop_box(im.size,first['point'])
            boxes=([full] if arm=='D' else [])+[crop]
        for box in boxes:
            view=im if box==full else im.crop(box)
            if native and self.name=='v3':
                view=view.copy()
                if view.width*view.height>1280*800:view.thumbnail((1280,800),Image.Resampling.LANCZOS)
            elif native and self.name=='owl':
                w,h=view.size
                dest=size32(view.size,8192)
                if math.prod(dest)>9800*1024:
                    f=math.sqrt(9800*1024/(w*h))
                    dest=tuple(max(32,32*math.floor(n*f/32)) for n in (w,h))
                view=view.resize(dest,Image.Resampling.BICUBIC)
            elif not native:
                cap=CAPS[arm] if arm in CAPS else int(arm)
                view=view.resize(size32(view.size,cap),Image.Resampling.LANCZOS)
            frames.append(view)
        mode=self.name if native else 'common'
        task=q if native else COMMON+q
        if ref:task+=f"\nA previous estimate was {normalize(first['point'],boxes[-1])}. Check visually and correct it if needed."
        msg=[dict(role='system',content=self.sys)] if native else []
        msg.append(dict(role='user',content=[{'type':'image'} for _ in frames]+[dict(type='text',text=task)]))
        proc=self.proc
        text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        inp=proc(images=frames,text=[text],padding=True,return_tensors='pt',do_resize=mode=='v3').to('cuda')
        for box,frame,(t,h,w) in zip(boxes,frames,inp.image_grid_thw.tolist(),strict=True):
            actual=[w*16,h*16]
            if mode!='v3':assert tuple(actual)==frame.size
            views.append(dict(box=box,sent=list(frame.size),actual=actual,tokens=t*w*h//4,
                          scale=[actual[i]/(box[i+2]-box[i]) for i in (0,1)]))
        tokens=sum(v['tokens'] for v in views)
        assert (inp.input_ids==proc.tokenizer.convert_tokens_to_ids('<|image_pad|>')).sum().item()==tokens
        limit={'owl':2048,'v3':11}.get(mode,32)
        out=self.model.generate(**inp,max_new_tokens=limit,do_sample=False,use_cache=True,
              pad_token_id=proc.tokenizer.pad_token_id,return_dict_in_generate=True,output_scores=not native)
        gen=out.sequences[0,inp.input_ids.shape[1]:]
        raw=proc.tokenizer.decode(gen,skip_special_tokens=True)
        status,pair=parse(raw,mode)
        point=project(pair,boxes[-1]) if pair else None
        if pair and mode=='v3':point=[round(a*(n-1)/1000) for a,n in zip(pair,im.size)]
        confidence=None
        if out.scores:
            ids=gen.tolist()
            num=[i for i,k in enumerate(ids) if proc.tokenizer.decode([k]).strip().isdigit()]
            if num:confidence=torch.stack([out.scores[i][0].float().softmax(0)[ids[i]] for i in num]).min().item()
        torch.cuda.synchronize()
        return dict(status=status,raw=raw,point=point,pair=pair,confidence=confidence,views=views,tokens=tokens,
               generated=len(gen),limit=limit,ms=(time.perf_counter()-started)*1000,peak=torch.cuda.max_memory_allocated()/2**20)
    def safe(self,*args):
        try:return self.predict(*args)
        except Exception as ex:
            trace=traceback.format_exc()
            oom=isinstance(ex,torch.cuda.OutOfMemoryError)
            if not oom:print(trace[-800:],flush=True)
        gc.collect()
        torch.cuda.empty_cache()
        return dict(status='oom' if oom else 'exception',point=None,raw='',trace=trace,ms=None,peak=torch.cuda.max_memory_allocated()/2**20,tokens=None,views=[],confidence=None)
def pilot(names):
    im=dev()
    for name in names:
        m=Engine(name)
        init=None
        for a in ['A','960','1280','1400','1920','2560','0','C','D','E','same','high']+(['native'] if m.sys else []):
            r=m.safe(im,'点击导出按钮' if a in ('1280','1920','0','native') else 'Click Export',a,init)
            if a=='A':init=r
            print(name,a,r['status'],str(r['raw'])[:125],r['tokens'],round(r['ms'] or 0),round(r['peak']),r['confidence'],flush=True)
            with (D/'dev.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(dict(model=name,arm=a,**r))+'\n')
            if r['status']=='exception':raise RuntimeError('failed dev')
        del m
        gc.collect()
        torch.cuda.empty_cache()
if __name__=='__main__':
    import sys
    pilot(sys.argv[1:])
