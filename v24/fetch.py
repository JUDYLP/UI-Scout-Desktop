"""Only retrieve evaluation files, never execute downloaded scripts."""
from pathlib import Path
import json,hashlib,subprocess,sys,random,concurrent.futures,urllib.parse
D=Path('eval-v24')
REV='210e78d3844251110bff86c95835ebd37a6930fa'
HF='https://huggingface.co/datasets/likaixin/ScreenSpot-Pro/resolve/'+REV+'/'
def get(item):
    name,url,digest=item
    path=D/name
    path.parent.mkdir(exist_ok=True,parents=True)
    if not path.exists():
        tmp=Path(str(path)+'.tmp')
        r=subprocess.run(['curl.exe' if sys.platform=='win32' else 'curl','-q','-fsSL','--proto','=https','--connect-timeout','12','--max-time','75','--retry','1',url,'-o',str(tmp)],capture_output=True)
        if r.returncode:return (name,r.returncode)
        if digest and hashlib.sha256(tmp.read_bytes()).hexdigest()!=digest:return (name,'hash')
        if name.endswith('.png') and not tmp.read_bytes().startswith(b'\x89PNG'):return (name,'format')
        tmp.replace(path)
    return (name,0)
def many(items,workers=10):
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        out=[]
        for i,p in enumerate(ex.map(get,items),1):
            out.append(p)
            if i%25==0:print(i,'ok',sum(not x[1] for x in out),flush=True)
    print(len(out),'failed',sum(bool(x[1]) for x in out),[x for x in out if x[1]][:3])
    return out
def pro(k):return ('pro/'+k,HF+urllib.parse.quote(k),None)
if __name__=='__main__':
    files=json.loads((D/'hf-pro').read_bytes())['siblings']
    if 'config' in sys.argv:
        ms=json.loads((D/'ms-model').read_bytes())['Data']['Files']
        many([('owl/'+f['Name'],'https://www.modelscope.cn/models/iic/GUI-Owl-1.5-2B-Instruct/resolve/master/'+f['Name'],f['Sha256']) for f in ms if f['Name'].endswith(('.txt','.json'))])
    if 'pro' in sys.argv:
        out=many([pro(f['rfilename']) for f in files if f['rfilename'].startswith('annotations/')])
        shots=[]
        for p,err in out:
            if err:continue
            data=json.loads((D/p).read_bytes())
            random.Random(2401).shuffle(data)
            shots.append(['images/'+r['img_filename'].removeprefix('images/') for r in data])
        sequence=list(dict.fromkeys(row[i] for i in range(max(map(len,shots))) for row in shots if i<len(row)))
        names={x['rfilename'] for x in files}
        assert all(k in names and '..' not in k for k in sequence),sequence[:2]
        log=many([pro(k) for k in sequence],12)
        (D/'fetch-pro.json').write_text(json.dumps(log))
