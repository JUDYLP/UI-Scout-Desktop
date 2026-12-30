"""Build a fixed, stratified sample. Inference only sees the public question manifest."""
from .core import *
import random,platform,importlib.metadata,sys
from PIL import Image
def inputs():
    files=[Path('models/v3/infer.py'),D/'owl-reference.txt',R/'V24_PROTOCOL.md',*map(Path,['v24/core.py','v24/engine.py','v24/freeze.py','v24/run.py','v24/score.py'])]
    for p in set(p for t in MODELS.values() for p in t if p):
        files.extend(f for f in p.iterdir() if f.suffix in {'.json','.safetensors','.txt'})
    return sorted(set(files))
def freeze(name,n):
    import torch
    base=D/name
    if (base/'lock.json').exists():raise FileExistsError(name)
    gold={}
    public=[]
    files=inputs()
    if name.startswith('pro'):
        for p in sorted((D/'pro/annotations').glob('*.json')):
            files.append(p)
            a=json.loads(p.read_bytes())
            random.Random(SEED).shuffle(a)
            for i,r in enumerate(a[:n]):
                shot=D/'pro/images'/r['img_filename'].removeprefix('images/')
                uid=f'{p.stem}-{i:03d}'
                pair=[('en',r['instruction']),('cn',r['instruction_cn'])]
                for lang,q in pair:
                    public.append(dict(id=uid+'-'+lang,screen=uid,image=shot.relative_to(D).as_posix(),lang=lang,q=q,rank=i))
                with Image.open(shot) as im:
                    assert list(im.size)==r['img_size']
                    im.verify()
                gold[uid]=dict(app=p.stem,category=r['group'],ui=r['ui_type'],bbox=r['bbox'],size=r['img_size'],digest=sha(shot),source=r['id'])
        assert len(public)==52*n
    else:
        from .secondary import prepare
        public,gold,extra=prepare(name)
        files.extend(extra)
    assert len(set(x['id'] for x in public))==len(public)
    for g in gold.values():
        l,t,r,b=g['bbox']
        assert l<=r and t<=b
    for q in public:q['digest']=gold[q['screen']]['digest']
    public.sort(key=lambda x:(x['rank'],x['id']))
    save(base/'questions.json',public)
    save(base/'gold.json',gold)
    files.extend([base/'questions.json',base/'gold.json'])
    fingerprints={p.as_posix():sha(p) for p in files}
    assert fingerprints[(D/'owl/model.safetensors').as_posix()]=='f6847dd4ded9506962f75dbc254346d16bb8173fec3a16b31088ded0eb439186'
    versions={k:importlib.metadata.version(k) for k in ('torch','transformers','peft','pillow','accelerate','torchvision','safetensors')}
    lock=dict(name=name,n=len(public),seed=SEED,python=sys.version,platform=platform.platform(),software=versions,
        gpu=torch.cuda.get_device_name(),vram=torch.cuda.get_device_properties(0).total_memory,cuda=torch.version.cuda,files=fingerprints)
    save(base/'lock.json',lock)
    save(R/(name+'-lock.json'),lock)
    print('locked',name,len(public),sha(base/'lock.json'))
if __name__=='__main__':freeze(sys.argv[1],int(sys.argv[2]))
