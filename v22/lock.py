"""Two locks: one before authoring questions and one before inference."""
from .core import *
import sys,shutil,hashlib
from pathlib import Path
import numpy as np,cv2
from PIL import Image
def export():
    best=read(D/'retry1/best.json')
    src=D/best['path']
    require(sha(src/'adapter_model.safetensors')==best['hash'],'checkpoint drift')
    shutil.copytree(src,O/'adapter')
    save(O/'adapter/run.json',dict(best=best,settings=read(D/'retry1/settings.json'),all_samples=sha(D/'retry1/used.json'),done=read(D/'retry1/done.json'),actual_microbatch='1 for groups with real or dense pages, 2 otherwise, effective batch 4'))
def file_digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hashed(files):
    return {p.relative_to(ROOT).as_posix():file_digest(p) for p in sorted(set(files))}
def manifest():
    files=list((ROOT/'v22').glob('*.py'))+list((ROOT/'v22').glob('*.json'))+[O/'protocol.md',ROOT/'backend.py',ROOT/'v21/model.py',ROOT/'v21/common.py',ROOT/'models/v3/manifest.json',D/'public/fetch.json',D/'retry1/used.json',ROOT/'scout22.py']
    files += [D/'critic/result.json',D/'critic/train.json']
    files.extend((D/'critic/epoch-1/v22').glob('*.*'))
    if read(D/'critic/result.json')['selected']:
        files.extend((O/'judge').glob('*.*'))
    for folder in [PARENT,O/'adapter',ROOT/'models/v3/base',ROOT/'models/v3/adapter']:
        files.extend(p for p in folder.iterdir() if p.is_file())
    for split in ['train','dev']:
        files+=list((D/split).glob('*.json'))
    return hashed(files)
def split_check(splits):
    mapping=read(ROOT/'v22/split.json')
    sources={Path(r['file']).stem:r for r in read(D/'public/fetch.json') if 'sha' in r}
    hashes=set();hosts=set();images={};near=[]
    for split in splits:
        for name in mapping[split]:
            r=sources[name];h=sha(D/'public'/r['file']);domain=r['url'].split('/')[2]
            require(h==r['sha'] and h not in hashes and domain not in hosts,'duplicate PDF or host')
            hashes.add(h);hosts.add(domain)
        if not (D/split/'images.json').exists():continue
        for f in ('images.json','extra_images.json'):
            for path,h in read(D/split/f).items():
                require(sha(D/path)==h,'image drift')
                if path in images:continue
                img=np.array(Image.open(D/path).convert('L').resize((32,32)),np.float32)
                freq=cv2.dct(img)[:8,:8].flatten()[1:]
                ph=(freq>np.median(freq))
                for other,(group,digest,feature) in images.items():
                    if group==split:continue
                    require(h!=digest,'identical image')
                    diff=int(np.count_nonzero(feature!=ph))
                    if diff<=5:near.append([path,other,diff])
                images[path]=(split,h,ph)
    return dict(documents=len(hashes),domains=len(hosts),images=len(images),near=near)
def freeze():
    require(not (D/'frozen.json').exists() and not (D/'blind').exists() and not (D/'annotation.json').exists(),'freeze order')
    audit=split_check(['train','dev','blind'])
    save(D/'frozen.json',dict(time=now(),files=manifest(),audit=audit));print(audit)
def seal():
    require(not (D/'test_lock.json').exists(),'already sealed')
    require(manifest()==read(D/'frozen.json')['files'],'freeze drift')
    audit=split_check(['train','dev','blind'])
    files=[D/'annotation.json',D/'frozen.json']+list((D/'blind').glob('*.json'))
    save(D/'test_lock.json',dict(time=now(),files=hashed(files),audit=audit));print(audit)
def verify():
    lock=read(D/'test_lock.json')
    require(manifest()==read(D/'frozen.json')['files'],'code or weights changed')
    for k,h in lock['files'].items():
        if k.endswith(('gold.json','extra.json','office_key.json','annotation.json')):continue
        require(sha(ROOT/k)==h,'changed input '+k)
    for name in ['images','extra_images']:
        for k,h in read(D/'blind'/(name+'.json')).items():require(sha(D/k)==h,'image changed')
    for card in read(D/'blind/pages.json').values():
        for p in card['pages']:require(sha(D/p['image'])==p['hash'],'page changed')
if __name__=='__main__':{'export':export,'freeze':freeze,'seal':seal,'verify':verify}[sys.argv[1]]()

