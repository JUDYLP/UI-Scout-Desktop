"""Local archives. Keep predictions, labels, source documents and adapters out of Git."""
import hashlib
import zipfile
from v23.common import *
from v23.lock import verify

def archive(suffix,base,paths):
    dest=O/('UI-Scout-v23-'+suffix+'.zip')
    entries={p.relative_to(base).as_posix():p for p in paths}
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for key,p in sorted(entries.items()):z.write(p,key)
    with zipfile.ZipFile(dest) as z:
        require(set(z.namelist())==set(entries),'archive scope')
        for key,p in entries.items():
            require(hashlib.sha256(z.read(key)).hexdigest()==sha(p),'archive check')
    print(dest.name,len(entries),dest.stat().st_size)
    return dest

def package():
    verify(True)
    for k,h in read(D/'first/seal.json').items():require(sha(D/'first'/k)==h,'changed prediction')
    adapter=O/'adapter'
    weight=adapter/'adapter_model.safetensors'
    require(sha(weight)==read(adapter/'run.json')['best']['hash'],'weight mismatch')
    model=archive('LoRA',adapter,[weight,adapter/'adapter_config.json',adapter/'run.json'])
    report=O/'v23-evaluation.pdf'
    paths=[report,O/'protocol.md',O/'README.md']
    paths.extend(O/'first'/f for f in ('metrics.json','integrity.json','diagnostics.json'))
    paths.extend(D/f for f in ('selection.json','full/train.jsonl','comparison/train.jsonl','refine/settings.json','numeric/settings.json'))
    summary=archive('results',ROOT,paths)
    entries=[model,summary,report,weight,O/'first/metrics.json',O/'first/integrity.json']
    (O/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(O).as_posix()+'\n' for p in entries),'utf8')

if __name__=='__main__':package()
