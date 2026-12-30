"""Materialize only the predeclared secondary samples."""
from .core import *
import random,zipfile,urllib.parse
from .fetch import many
def select(a):
    random.Random(SEED).shuffle(a)
    return a[:4]
def groups(name):
    if name=='v2':
        for p in sorted((D/'v2').glob('screenspot_*_v2.json')):
            yield p,p.stem.split('_')[1],select(json.loads(p.read_bytes()))
    elif name=='venus':
        p=D/'venus/instruction/element_grounding.json'
        data=json.loads(p.read_bytes())
        for domain in ['desktop','mobile','web']:
            yield p,domain,select([r for r in data if r['img_filename'].startswith(domain+'/')])
    else:raise ValueError(name)
def download():
    d=json.loads((D/'hf-venus').read_bytes())
    url='https://huggingface.co/datasets/inclusionAI/VenusBench-GD/resolve/'+d['sha']+'/'
    files={r['rfilename']:r.get('lfs',{}).get('sha256') for r in d['siblings']}
    imgs={'images/'+r['img_filename'] for _,_,a in groups('venus') for r in a}
    assert len(imgs)<=12 and all('..' not in s for s in imgs)
    out=many([('venus/'+s,url+urllib.parse.quote(s),files[s]) for s in sorted(imgs)])
    if any(r[1] for r in out):raise RuntimeError(out)
def prepare(name):
    from PIL import Image
    public,keys,files=[],{},[Path(__file__),D/('hf-'+name)]
    if name=='v2':
        archive=D/'v2/screenspotv2_image.zip'
        assert sha(archive)=='750555b8b06e3898634c610cd904600feb7ec7ca530e625a00c1416a73d829ee'
        z=zipfile.ZipFile(archive)
        names={Path(n).name:n for n in z.namelist() if not n.startswith('__MACOSX')}
    for p,domain,rows in groups(name):
        files.append(p)
        for i,r in enumerate(rows):
            uid=f'{name}-{domain}-{i:02d}'
            fn=r['img_filename']
            assert '..' not in fn and not Path(fn).is_absolute()
            img=D/name/'images'/fn
            pair=[('en',r['instruction'])]
            b=r['bbox']
            if name=='v2':
                img.parent.mkdir(parents=True,exist_ok=True)
                img.write_bytes(z.read(names[Path(fn).name]))
                b=[b[0],b[1],b[0]+b[2],b[1]+b[3]]
            else:pair.append(('cn',r['instruction_zh']))
            with Image.open(img) as im:
                w,h=im.size
                im.verify()
            assert 0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h
            keys[uid]=dict(app=r.get('data_source',fn.split('/')[1] if '/' in fn else domain),category=domain,ui=r['data_type'],bbox=b,size=[w,h],digest=sha(img),source=fn)
            for lang,q in pair:
                public.append(dict(id=uid+'-'+lang,screen=uid,image=img.relative_to(D).as_posix(),lang=lang,q=q,rank=i))
    assert len(keys)==12
    if name=='v2':z.close()
    return public,keys,files
if __name__=='__main__':download()
