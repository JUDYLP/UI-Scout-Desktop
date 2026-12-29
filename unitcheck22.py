"""Post-blind program-assisted unit check. Reads predictions, never keys."""
from v22.core import *
from v22.model import setup,predict
from PIL import Image
import sys,os,subprocess,copy
from pathlib import Path
def examine(model,t,card,dest):
    result=copy.deepcopy(t)
    if not t['page']:return result
    k=t['job']['doc'];arm=t['arm']
    item=card['pages'][t['page']-1]
    require(sha(D/item['image'])==item['hash'],'page mismatch')
    with Image.open(D/item['image']) as im:
        w,h=im.size
        roi=[0,0,w,int(h*.42)]
        name=dest/(arm+'-'+k+'-head.png')
        im.crop(roi).save(name)
    q='仔细查看这张表的标题和表头，逐字抄写标注的计量单位，保留倍率前缀。只输出单位，不要输出数字，没有明确标注回答未知。'
    unit=predict(model,[dict(image=str(name),q=q,size=1400)],bs=1)[0].strip()
    conflict=unit in ('','未知') or unit!=t['unit']
    result.update(header_unit=unit,unit_review=conflict,header_box=roi)
    if conflict:
        for val in result['values']:val['review']=True
    return result
def replay():
    dest=D/'unit-replay';dest.mkdir(exist_ok=False)
    cards=read(D/'blind/pages.json')
    model=setup(O/'adapter');net=model[1]
    net.load_adapter(str(PARENT),adapter_name='old',is_trainable=False)
    for arm in ('v22','v21'):
        net.set_adapter('v22' if arm=='v22' else 'old')
        out=[]
        for t in read(D/'first'/(arm+'-office.json')):
            if t['job'].get('negative'):continue
            k=t['job']['doc']
            result=examine(model,t,cards[k],dest)
            print(arm,k,t['unit'],result.get('header_unit'))
            out.append(result)
        save(dest/(arm+'.json'),out)
    save(dest/'seal.json',{p.name:sha(p) for p in dest.iterdir()})
def local(path):
    src=Path(path).resolve(strict=True)
    require(src.parent==(D/'local').resolve(),'give the local result folder')
    t=read(src/'trace.json');require(isinstance(t,dict) and t['page'],'whole PDF trace required')
    dest=src/'unit-review';dest.mkdir(exist_ok=False)
    card=read(src/'source.json')
    model=setup(PARENT if t['arm']=='v21' else O/'adapter')
    result=examine(model,t,card,dest)
    for name in ('source.json','request.json'):save(dest/name,read(src/name))
    save(dest/'trace.json',result)
    runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    subprocess.run([os.environ.get('SCOUT_DOC_PY',str(runtime)),'-I','-B','-X','utf8',str(ROOT/'v22/localdoc.py'),'xlsx',str(dest)],cwd=ROOT,check=True)
    print(result['unit'],result['header_unit'],result['unit_review'],dest)
if __name__=='__main__':
    if sys.argv[1]=='--replay':replay()
    else:local(sys.argv[1])
