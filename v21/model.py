from .common import *
from PIL import Image
import torch,backend,contextlib,gc
from peft import LoraConfig
SEED=211201
def setup(training=False,checkpoint=None):
 os.environ['SCOUT_V31']='0'
 torch.manual_seed(SEED)
 require(torch.cuda.is_available(),'GPU unavailable')
 proc,net=backend.large('v3');proc.tokenizer.padding_side='left'
 if training:
  cfg=LoraConfig(r=8,lora_alpha=16,lora_dropout=.05,bias='none',target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM')
  net.add_adapter('table21',cfg)
 else:net.load_adapter(str(checkpoint),adapter_name='table21',is_trainable=False)
 net.set_adapter('table21')
 for name,param in net.named_parameters():
  param.requires_grad_(bool(training and 'table21' in name and 'lora_' in name and 'visual' not in name))
 net.eval()
 return proc,net
def prep(proc,root,batch):
 texts=[];images=[]
 for r in batch:
  with Image.open(root/r['image']) as im:images.append(im.convert('RGB'))
  q=f"这是{r['nrows']}行、{r['ncols']}列的数据区。"+r['prompt']
  texts.append(proc.apply_chat_template([dict(role='user',content=[dict(type='image'),dict(type='text',text=q)])],tokenize=False,add_generation_prompt=True))
 return proc(images=images,text=texts,padding=True,return_tensors='pt').to('cuda')
@torch.inference_mode()
def infer(model,root,rows,base=False,bs=5):
 proc,net=model;net.eval();outs=[];tok=proc.tokenizer
 with net.disable_adapter() if base else contextlib.nullcontext():
  for i in range(0,len(rows),bs):
   batch=rows[i:i+bs]
   tokens=prep(proc,root,batch)
   result=net.generate(**tokens,max_new_tokens=15,do_sample=False,use_cache=True,pad_token_id=tok.pad_token_id)
   outs.extend(tok.batch_decode(result[:,tokens.input_ids.shape[1]:],skip_special_tokens=True))
 return outs
def train_loss(model,root,batch):
 proc,net=model;tok=proc.tokenizer;inp=prep(proc,root,batch)
 ans=[tok.encode(r['answer']+tok.eos_token,add_special_tokens=False) for r in batch]
 m=max(map(len,ans))
 target=torch.tensor([a+[-100]*(m-len(a)) for a in ans],device='cuda')
 inp['input_ids']=torch.cat([inp.input_ids,target.masked_fill(target==-100,tok.pad_token_id)],1)
 inp['attention_mask']=torch.cat([inp.attention_mask,(target!=-100).long()],1)
 if 'mm_token_type_ids' in inp:
  inp['mm_token_type_ids']=torch.cat([inp.mm_token_type_ids,torch.zeros_like(target)],1)
 logits=net(**inp,use_cache=False,logits_to_keep=m+1).logits[:,:-1].float()
 return torch.nn.functional.cross_entropy(logits.reshape(-1,logits.size(-1)),target.reshape(-1))
def metrics(data,raw):
 require(len(data)==len(raw),'predictions')
 correct=[norm(y)==x['answer'] for x,y in zip(data,raw)]
 grouped={}
 for x,v in zip(data,correct):grouped.setdefault(x['pair'],[]).append(v)
 return dict(exact=sum(correct),n=len(data),both=sum(len(a)==2 and all(a) for a in grouped.values()),pairs=len(grouped))
def train():
 path=P/'fit';path.mkdir(exist_ok=False)
 rng=random.Random(SEED);start=time.monotonic()
 data=read(P/'train/tasks.json');dev=read(P/'dev/tasks.json')
 model=setup(True);proc,net=model
 params=[p for p in net.parameters() if p.requires_grad]
 require(len(params)>0,'no trainable parameters')
 opt=torch.optim.AdamW(params,lr=7e-5,weight_decay=.005)
 settings=dict(seed=SEED,ntrain=len(data),ndev=len(dev),epochs=2,batch=4,lr=7e-5,rank=8,parameters=sum(p.numel() for p in params),base=read(ROOT/'models/v3/manifest.json')['revision'],torch=str(torch.__version__),gpu=torch.cuda.get_device_name(),started=now())
 save(path/'settings.json',settings)
 print(settings)
 history=[];best=(-1,-1)
 for epoch in range(settings['epochs']+1):
  if epoch:
   net.train();rng.shuffle(data);losses=[]
   for i in range(0,len(data),settings['batch']):
    batch=data[i:i+settings['batch']]
    opt.zero_grad(set_to_none=True)
    loss=train_loss(model,P/'train/ready',batch)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
    opt.step()
    losses.append(float(loss.detach()))
    if i%64==0 or i+4>=len(data):
     record=dict(epoch=epoch,count=i+len(batch),loss=round(sum(losses[-16:])/len(losses[-16:]),4),secs=round(time.monotonic()-start,1),peak_gib=round(torch.cuda.max_memory_allocated()/2**30,2))
     print(record)
     with (path/'loss.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
   checkpoint=path/f'epoch-{epoch}'
   net.save_pretrained(str(checkpoint),selected_adapters=['table21'],safe_serialization=True,save_embedding_layers=False)
  pred=infer(model,P/'dev/ready',dev,base=epoch==0)
  m=metrics(dev,pred);history.append(dict(epoch=epoch,**m))
  print('dev',epoch,m);save(path/f'dev{epoch}.json',pred);save(path/'history.json',history)
  if epoch and (m['exact'],m['both'])>best:
   best=(m['exact'],m['both'])
   adapter=checkpoint/'table21'
   save(path/'best.json',dict(epoch=epoch,path=str(adapter.relative_to(P)),hash=sha(adapter/'adapter_model.safetensors'),dev=m))
 save(path/'done.json',dict(finished=now(),seconds=time.monotonic()-start))
if __name__=='__main__':train()
