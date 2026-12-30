"""Future offline LoRA work. Importing this module never starts a training job."""
from .core import *
import sys,random
def profile():
    import torch
    if not torch.cuda.is_available():return dict(device='cpu',training=False,free_mib=0)
    free,total=torch.cuda.mem_get_info()
    return dict(device=torch.cuda.get_device_name(),free_mib=free//2**20,total_mib=total//2**20,
                bf16=torch.cuda.is_bf16_supported(),profile_gib=48 if total>=45*2**30 else 24 if total>=22*2**30 else 12)
def verify_data(root,items,blocked):
    digests=set(blocked)
    paths=[]
    for x in items:
        p=(root/x['image']).resolve()
        if not p.is_relative_to(root.resolve()) or p.is_relative_to(D.resolve()):raise ValueError('outside train root')
        d=sha(p)
        if d!=x['sha256'] or d in digests:raise ValueError('split overlap or changed image')
        paths.append(p)
    return paths
def checkpoint(path,model,optimizer,scheduler,step,identity,cuda=False):
    import torch
    parameters={n:p.detach().cpu() for n,p in model.named_parameters() if p.requires_grad}
    tmp=path.with_suffix('.writing')
    torch.save(dict(identity=identity,step=step,parameters=parameters,optimizer=optimizer.state_dict(),
                 scheduler=scheduler.state_dict(),rng=torch.get_rng_state(),python=random.getstate(),
                 cuda=torch.cuda.get_rng_state_all() if cuda else None),tmp)
    tmp.replace(path)
def restore(path,model,optimizer,scheduler,identity):
    import torch
    state=torch.load(path,map_location='cpu',weights_only=True)
    if state['identity']!=identity:raise ValueError('training inputs or configuration changed')
    if set(state['parameters'])!={n for n,p in model.named_parameters() if p.requires_grad}:raise ValueError('incompatible model')
    with torch.no_grad():
        for n,p in model.named_parameters():
            if p.requires_grad:p.copy_(state['parameters'][n])
    optimizer.load_state_dict(state['optimizer'])
    scheduler.load_state_dict(state['scheduler'])
    torch.set_rng_state(state['rng'])
    random.setstate(state['python'])
    if state['cuda'] is not None:torch.cuda.set_rng_state_all(state['cuda'])
    return state['step']
def train(spec):
    import torch
    from PIL import Image
    from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
    from peft import get_peft_model,LoraConfig
    cfg=json.loads(spec.read_bytes())
    root=Path(cfg['train_root'])
    out=Path(cfg['output'])
    if any(out.resolve().is_relative_to(p.resolve()) for p in [D,Path('models'),Path('office-tests'),root]):raise ValueError('protected output')
    src=root/'manifest.jsonl'
    items=list(lines(src))
    if not items or any(x['split']!='train' for x in items):raise ValueError('only training rows permitted')
    blocked=json.loads(Path(cfg['excluded_hashes']).read_bytes())
    if not blocked:raise ValueError('provide exclusion digests')
    images=verify_data(root,items,blocked)
    path=Path(cfg['base'])
    identity={'config':sha(spec),'manifest':sha(src),'blocked':sha(cfg['excluded_hashes']),
              'code':sha(__file__),'base':{p.name:sha(p) for p in sorted(path.iterdir()) if p.suffix in ['.json','.safetensors','.txt']}}
    state=out/'latest.pt'
    if out.exists() and not state.exists() and any(out.iterdir()):raise FileExistsError(out)
    out.mkdir(exist_ok=True,parents=True)
    hw=profile()
    if not hw.get('bf16'):raise RuntimeError('BF16 CUDA required for this profile')
    seed=cfg['seed']
    torch.manual_seed(seed)
    random.seed(seed)
    processor=AutoProcessor.from_pretrained(str(path),local_files_only=True)
    model=Qwen3VLForConditionalGeneration.from_pretrained(str(path),local_files_only=True,device_map={'':0},dtype=torch.bfloat16,use_safetensors=True,use_kernels=False)
    model=get_peft_model(model,LoraConfig(r=cfg['rank'],lora_alpha=2*cfg['rank'],lora_dropout=0.0,
                  task_type='CAUSAL_LM',target_modules=r'.*language_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)$'))
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    model.train()
    opt=torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),lr=cfg['lr'])
    order=[]
    for epoch in range(cfg['epochs']):
        indices=list(range(len(items)))
        random.Random(seed+epoch).shuffle(indices)
        order.extend(indices)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(order))
    start=restore(state,model,opt,sched,identity) if state.exists() else 0
    save(out/'identity.json',dict(identity=identity,hardware=hw))
    for step in range(start,len(order)):
        idx=order[step]
        x=items[idx]
        with Image.open(images[idx]) as f:im=f.convert('RGB')
        im=im.resize(size32(im.size,cfg['cap']),Image.Resampling.LANCZOS)
        msg=[dict(role='user',content=[dict(type='image'),dict(type='text',text=x['question'])])]
        prefix=processor.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        full=processor.apply_chat_template(msg+[dict(role='assistant',content=x['answer'])],tokenize=False,add_generation_prompt=False)
        def encode(s):return processor(text=[s],images=[im],do_resize=False,return_tensors='pt')
        pre=encode(prefix).input_ids
        batch=encode(full)
        assert torch.equal(batch.input_ids[:,:pre.size(1)],pre) and batch.input_ids.size(1)>pre.size(1)
        batch['labels']=batch.input_ids.clone()
        batch['labels'][:,:pre.size(1)]=-100
        opt.zero_grad(set_to_none=True)
        loss=model(**batch.to('cuda'),use_cache=False).loss
        if not torch.isfinite(loss):raise ArithmeticError(step)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0,error_if_nonfinite=True)
        opt.step()
        sched.step()
        if (step+1)%cfg['save_every']==0 or step+1==len(order):
            checkpoint(state,model,opt,sched,step+1,identity,True)
            print(step+1,float(loss.detach()),flush=True)
    model.save_pretrained(out/'adapter',safe_serialization=True)
if __name__=='__main__':
    if sys.argv[1:2]==['fit']:train(Path(sys.argv[2]))
    else:print(json.dumps(profile()))
