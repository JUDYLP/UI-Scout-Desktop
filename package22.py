from v22.core import *
from pathlib import Path
import zipfile
def pack(name,files,base):
    dest=O/('UI-Scout-v22'+name+'.zip')
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for f in sorted(set(files)):
            if f.is_file():z.write(f,f.relative_to(base))
    with zipfile.ZipFile(dest) as z:require(not z.testzip(),'zip issue')
    return dest
def all_files(folder):return list(folder.rglob('*'))
if __name__=='__main__':
    from v22.lock import verify
    verify()
    for f,h in read(D/'test_lock.json')['files'].items():require(sha(ROOT/f)==h,'drift')
    for f,h in read(D/'first/seal.json').items():require(sha(D/'first'/f)==h,'prediction drift')
    adapter=pack('-LoRA',all_files(O/'adapter'),O/'adapter')
    labels=[ROOT/'v22/split.json',D/'annotation.json',D/'public/fetch.json']
    for part in ['train','dev','blind']:
        labels+=list((D/part).glob('*.json'))
        for name in ['images','extra_images']:
            labels.extend((D/k).resolve() for k in read(D/part/(name+'.json')))
    labels+=[D/'retry1/used.json',D/'critic/train.json']
    data=pack('-data',labels,ROOT)
    code=list((ROOT/'v22').glob('*.*'))+[ROOT/k for k in ('unitcheck22.py','unitreport22.py','diagnose22.py','review22.py','verify22.py','check22.cjs','report22.py','scout22.py','package22.py','HANDOVER-v22.md')]
    files=code+[f for f in all_files(O) if f.suffix!='.zip']+list(D.glob('*.log'))+list(D.glob('*.json'))
    for name in ['pilot','fit','retry1','critic','first','validation','unit-replay']:files+=all_files(D/name)
    main=pack('',files,ROOT)
    entries=[main,adapter,data,O/'v22-evaluation.pdf',O/'adapter/adapter_model.safetensors']
    (O/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(O).as_posix()+'\n' for p in entries),'utf8')
    print([(f.name,f.stat().st_size) for f in entries])



