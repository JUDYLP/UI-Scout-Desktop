"""Freeze code and weights before viewing test pages. Seal test data separately."""
import hashlib,sys
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np,cv2
from PIL import Image
from v22.lock import hashed,file_digest
from .common import *

def files():
    paths=[O/'protocol.md',ROOT/'backend.py',ROOT/'scout23.py',ROOT/'run.cmd',ROOT/'local-env.cmd',
           ROOT/'models/v3/manifest.json',D/'public/fetch.json',D/'selection.json',D/'labels-train.json',D/'labels-dev.json',
           ROOT/'training/v21/questions.json']
    for name in ('v21','v22','v23'):
        paths.extend((ROOT/name).glob('*.py'))
    paths.extend((ROOT/'v23').glob('*.json'))
    for folder in [PARENT,O/'adapter',ROOT/'models/v3/base',ROOT/'models/v3/adapter']:
        paths.extend(p for p in folder.iterdir() if p.is_file())
    for split in ['train','dev']:
        paths+=list((D/split).glob('*.json'))
    for run in ['comparison','full']:
        paths+=[D/run/x for x in ['settings.json','done.json','train.jsonl']]
    for run in ('refine','numeric','review_probe'):
        paths.extend((D/run).glob('*.json'))
    paths.extend((D/'selection_shared').glob('*.json'))
    paths.extend((D/'numeric').glob('*/*.json'))
    paths.extend((D/'refine').glob('*/*.json'))
    paths.extend([ROOT/'verify23.py',ROOT/'v22/split.json',ROOT/'training/v22/public/fetch.json'])
    return hashed(paths)

def audit():
    old=ROOT/'training/v22'
    sources={}
    for version,base in [('v22',old),('v23',D)]:
        records={Path(x['file']).stem:x for x in read(base/'public/fetch.json')}
        for group,names in read(ROOT/version/'split.json').items():
            for name in names:
                r=records[name]
                h=file_digest(base/'public'/r['file']);domain=urlsplit(r['url']).hostname
                require(h==r['sha'],'source drift')
                for other,(host,sha256) in sources.items():
                    require(h!=sha256 and domain!=host,f'overlap {name} {other}')
                sources[version+'/'+name]=(domain,h)
    paths={}
    for group in ('train','dev','blind'):
        inventory=D/group/'hash.json'
        if not inventory.exists():continue
        for name,h in read(inventory).items():
            path=(D/name).resolve(strict=True)
            require(file_digest(path)==h,'image drift')
            require(path not in paths,'reused path')
            paths[path]=group
    current=len(paths)
    for group in ('dev','blind','train'):
        for f in ('images.json','extra_images.json'):
            if not (old/group/f).exists():continue
            for name in read(old/group/f):
                img=(old/name).resolve(strict=True)
                paths.setdefault(img,'train' if group=='train' else 'v22_holdout')
    for r in read(ROOT/'training/v21/questions.json'):
        paths[ROOT/'training/v21/blind/ready'/r['image']]='v21_regression'
    seen=[];near=[]
    for p,group in paths.items():
        with Image.open(p) as image:
            pixels=image.convert('RGB')
            digest=hashlib.sha256(pixels.tobytes()).digest()
            freq=cv2.dct(np.asarray(pixels.convert('L').resize((32,32)),np.float32))[:8,:8].flatten()[1:]
            code=int.from_bytes(np.packbits(freq>np.median(freq)),'big')
        for prior,g,d,h in seen:
            if g==group:continue
            require(d!=digest,'identical pixels '+str(p)+' '+str(prior))
            dist=(code^h).bit_count()
            if dist<=5:near.append([p.relative_to(ROOT).as_posix(),prior.relative_to(ROOT).as_posix(),dist])
        seen.append((p,group,digest,code))
    return dict(domains=len(sources),documents=len(sources),current_images=current,all_images=len(paths),near=near)

def freeze():
    require(all(not (D/x).exists() for x in ('frozen.json','labels-blind.json','blind','first')),'freeze order')
    for v in (PARENT,O/'adapter'):
        require(sha(v/'adapter_model.safetensors')==read(v/'run.json')['best']['hash'],'weights')
    checks=audit()
    save(D/'frozen.json',dict(files=files(),audit=checks,time=now()))
    print('frozen',len(checks['near']))

def check_scope(gold,jobs,key,cards,docs):
    real=[r for r in gold if r['kind']!='dense']
    require(len(real)>=120 and len(gold)-len(real)==80,'question count')
    require(len(set(docs))==8 and {r['doc'] for r in real}==set(docs)==set(key)==set(cards),'source coverage')
    require([j['doc'] for j in jobs[:-1]]==docs and jobs[-1].get('negative'),'office scope')
    for job in jobs[:-1]:
        doc=job['doc']
        refs=key[doc]
        require(set(job)=={'doc','title','version','rows','col'},'unexpected job fields')
        require(len(refs)==3 and len(set(job['rows']))==3,'three distinct rows')
        require(all(r in real and r['doc']==doc and r['page']==refs[0]['page'] and r['unit']==refs[0]['unit']
                    and r['col']==job['col'] and r['row']==name and r['year']==job['version']
                    and r['title']==job['title'] and number(r['answer']) not in (None,'空')
                    for r,name in zip(refs,job['rows'],strict=True)),'office references '+doc)
        require(all(1<=r['page']<=len(cards[doc]['pages']) for r in real if r['doc']==doc),'page range')

def seal():
    require(not (D/'test_lock.json').exists() and not (D/'first').exists(),'seal order')
    require(files()==read(D/'frozen.json')['files'],'drift')
    checks=audit()
    gold=read(D/'blind/gold.json')
    check_scope(gold,read(D/'blind/jobs.json'),read(D/'blind/office_key.json'),read(D/'blind/pages.json'),
                read(ROOT/'v23/split.json')['blind'])
    require(read(D/'blind/input.json')==[dict(image=r['image'],q=ask(r['row'],r['col'])) for r in gold],'alignment')
    paths=[D/'labels-blind.json',D/'frozen.json',ROOT/'training/v21/blind/tasks.json']+list((D/'blind').glob('*.json'))
    paths.extend(ROOT/'training/v21/blind/ready'/r['image'] for r in read(ROOT/'training/v21/questions.json'))
    save(D/'test_lock.json',dict(files=hashed(paths),time=now(),audit=checks))
    print('sealed',len(gold),len(checks['near']))

def verify(scoring=False):
    for name,h in read(D/'test_lock.json')['files'].items():
        if not scoring and Path(name).name in ('gold.json','office_key.json','labels-blind.json','tasks.json'):continue
        require(file_digest(ROOT/name)==h,'file changed '+name)
    require(files()==read(D/'frozen.json')['files'],'model or code drift')
    for k,h in read(D/'blind/hash.json').items():require(sha(D/k)==h,'image changed')
    for card in read(D/'blind/pages.json').values():
        require(sha(D/'public'/card['file'])==card['sha'],'PDF changed')
        for p in card['pages']:require(sha(D/p['image'])==p['hash'],'page changed')

if __name__=='__main__':
    if sys.argv[1]=='audit':
        a=audit();print({**a,'near':len(a['near'])},a['near'][:3])
    else:{'freeze':freeze,'seal':seal,'verify':verify}[sys.argv[1]]()
