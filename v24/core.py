"""Offline, no test labels. Paths resolve relative to the project root."""
from pathlib import Path
import os,json,hashlib,ast,re,math
D=Path(os.getenv('SCOUT_EVAL','eval-v24'))
R=Path(os.getenv('SCOUT_RESULTS','office-tests/v24'))
BASE=Path(os.getenv('SCOUT_BASE','models/v3/base'))
MODELS={'base':(BASE,None),'v3':(BASE,Path('models/v3/adapter')),
        'owl':(D/'owl',None),'v23':(BASE,Path('office-tests/v23/adapter'))}
SEED=2401
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.writing')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)
def literal(path,key):
    for x in ast.parse(Path(path).read_text(encoding='utf-8-sig')).body:
        if isinstance(x,ast.Assign) and getattr(x.targets[0],'id',None)==key:return ast.literal_eval(x.value)
    raise KeyError(key)
def system(model):
    if model=='owl':return literal(D/'owl-reference.txt','only_two_action_system_prompt')
    if model=='v3':return literal('models/v3/infer.py','SYS')
    return ''
def parse(s,mode='common'):
    s=s.strip()
    if s.lower() in ('missing','ambiguous','none','not found','infeasible','infeasible()','无法定位','无法确定'):return 'abstain',None
    if mode=='owl':
        matches=re.findall(r'\((\d+),\s*(\d+)\)',s) or re.findall(r'\[(\d+), (\d+)\]',s)
        pair=matches[-1] if matches else None
    else:
        pattern=r'(\d{1,4})\s*[,，]\s*(\d{1,4})'
        m=re.fullmatch(pattern,s)
        if mode!='v3' and not m:
            m=re.fullmatch(r'\[\s*'+pattern+r'\s*\]',s) or re.fullmatch(r'\(\s*'+pattern+r'\s*\)',s)
        pair=m.groups() if m else None
    if pair and max(map(int,pair))<=(999 if mode=='v3' else 1000):return 'ok',list(map(int,pair))
    return 'invalid',None
def crop_box(size,p):
    out=[]
    for n,v in zip(size,p):
        d=max(1,n//2)
        a=max(0,min(n-d,round(v-d/2)))
        out.append((a,a+d))
    return [out[0][0],out[1][0],out[0][1],out[1][1]]
def project(pair,box):
    return [box[i]+pair[i]*(box[i+2]-box[i])/1000 for i in (0,1)]
def normalize(point,box):
    return [round(1000*(point[i]-box[i])/(box[i+2]-box[i])) for i in (0,1)]
def size32(size,cap):
    k=min(1,cap/max(size)) if cap else 1
    return tuple(max(32,32*round(x*k/32)) for x in size)
def hit(p,b):
    return bool(p is not None and b[0]<=p[0]<=b[2] and b[1]<=p[1]<=b[3])
def lines(path):
    if path.exists():
        with path.open(encoding='utf8') as f:
            for line in f:yield json.loads(line)
