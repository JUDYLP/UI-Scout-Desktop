"""Local-only locator. Never executes mouse or keyboard actions."""
from pathlib import Path
import os,threading,importlib.util,gc,json
os.environ.update(USE_HUB_KERNELS="NO",HF_HUB_DISABLE_PROGRESS_BARS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
ROOT=Path(__file__).resolve().parent/'models'
_lock=threading.RLock()
_cache={}
def module(k):
 if k not in _cache:
  spec=importlib.util.spec_from_file_location('scout_'+k,ROOT/k/'infer.py')
  m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  _cache[k]=m
 return _cache[k]
def large(k):
 import torch
 if _cache.get('loaded')!=k:
  for name in ['loaded','network']:_cache.pop(name,None)
  gc.collect()
  if torch.cuda.is_available():torch.cuda.empty_cache()
  folder=ROOT/k/'base'
  cfg=json.loads((ROOT/k/'manifest.json').read_text(encoding='utf8'))
  if not (folder/'READY').exists() or (folder/'READY').read_text().strip()!=cfg['revision']:
   raise FileNotFoundError(k+' 基座尚未就绪，请运行 fetch.py')
  from transformers import AutoTokenizer,AutoProcessor,Qwen3VLForConditionalGeneration,AutoModelForCausalLM
  from peft import PeftModel
  tok=(AutoTokenizer if k=='v1' else AutoProcessor).from_pretrained(str(folder),local_files_only=True)
  base=(AutoModelForCausalLM if k=='v1' else Qwen3VLForConditionalGeneration).from_pretrained(str(folder),local_files_only=True,use_kernels=False,device_map={'':0 if torch.cuda.is_available() else 'cpu'},dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32,use_safetensors=True)
  adapter=ROOT/k/'adapter'
  if k=='v3' and os.getenv('SCOUT_V31')=='1':adapter=ROOT/k/'adapter31'
  _cache['network']=(tok,PeftModel.from_pretrained(base,str(adapter),local_files_only=True).eval())
  _cache['loaded']=k
 return _cache['network']
def _local(image,query,mode='auto',nodes=None):
 nodes=nodes or []
 query=query.strip()
 k=mode
 def result(status,reason,**fields):return dict(status=status,engine=k,reason=reason,**fields)
 if not query:return result('review','请输入目标')
 with _lock:
  try:
   if k=='auto':
    k='v1' if nodes and len(nodes)<=10 else ('v2' if query in module('v2').cn+module('v2').names else 'v3')
   if k=='v1':
    if not 1<=len(nodes)<=10:return result('review','请提供 1 至 10 个控件，或选择整屏视觉')
    pred=module(k).locate(*large(k),query,nodes)
    if pred['status']=='candidate':
     node=next(n for n in nodes if n['id']==pred['id'])
     if sum(n['name']==node['name'] and n.get('enabled') for n in nodes)>1:return result('ambiguous','同名控件，请人工核对')
     x,y,u,v=node['bbox']
     if x>=u or y>=v:return result('review','控件位置无效')
     pred.update(x=int((x+u)/2),y=int((y+v)/2))
   elif k=='v2':
    import numpy as np
    m=module(k);pred=m.locate(m.detect(np.asarray(image.convert('L'))),query)
   elif k=='v3':
    pred=module(k).locate(*large(k),image,query)
   else:return result('unsupported','未知路线')
   if pred['status']=='candidate':
    if not (0<=pred['x']<image.width and 0<=pred['y']<image.height):return result('review','超出画面范围')
    return result('candidate','仅为建议，执行前请核对',x=int(pred['x']),y=int(pred['y']))
   return result(pred['status'],{'missing':'没有找到目标','ambiguous':'目标不唯一','unsupported':'图标不支持此指令'}.get(pred['status'],'请人工复核'))
  except Exception as e:return result('review',type(e).__name__+' '+str(e)[:220])

# Separate CUDA lifetimes. Inputs stay in anonymous pipes on this PC.
import sys,subprocess,io,base64,atexit
_worker=None
_key=None
def close_worker():
 global _worker,_key
 if _worker is not None:
  child=_worker;_worker=None;_key=None
  try:
   child.stdin.close()
   child.wait(timeout=6)
  except (OSError,subprocess.TimeoutExpired):
   child.kill();child.wait()
  child.stdout.close()
def locate(image,query,mode='auto',nodes=None):
 global _worker,_key
 k=mode
 with _lock:
  try:
   if k=='auto':
    k='v1' if nodes and len(nodes)<=10 else ('v2' if query.strip() in module('v2').cn+module('v2').names else 'v3')
   edition='1' if k=='v31' else os.getenv('SCOUT_V31','0')
   if k=='v31':k='v3'
   if k not in ('v1','v3'):return _local(image,query,k,nodes)
   key=(k,edition)
   if _key!=key or _worker is None or _worker.poll() is not None:
    close_worker()
    _worker=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--worker'],env=dict(os.environ,SCOUT_V31=edition),stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    _key=key
   buf=io.BytesIO()
   if k=='v3':image.save(buf,format='PNG')
   msg=[k,query,nodes if k=='v1' else [],image.size,base64.b64encode(buf.getvalue()).decode()]
   _worker.stdin.write(json.dumps(msg).encode()+b'\n');_worker.stdin.flush()
   line=_worker.stdout.readline()
   if not line:raise RuntimeError('推理进程已退出，请检查剩余内存')
   result=json.loads(line)
   if k=="v3" and edition=="1":result["engine"]="v3.1"
   return result
  except Exception as e:
   close_worker()
   return dict(status='review',engine=k,reason=str(e)[:160])
atexit.register(close_worker)
if __name__=='__main__' and sys.argv[1:]==['--worker']:
 from PIL import Image
 import contextlib
 for line in sys.stdin.buffer:
  try:
   k,q,nodes,size,data=json.loads(line)
   image=Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB') if data else Image.new('L',size)
   with contextlib.redirect_stdout(sys.stderr):out=_local(image,q,k,nodes)
  except Exception as e:out=dict(status='review',engine='local',reason=str(e)[:160])
  print(json.dumps(out),flush=True)

