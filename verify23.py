"""Recount from sealed raw answers and re-open workbooks without loading a model."""
from pathlib import Path
import sys,collections,hashlib
from decimal import Decimal
sys.path.insert(0,str(Path.cwd()))
from v23.common import *
from openpyxl import load_workbook

def check():
    src=D/'first';out=O/'first'
    m=read(out/'metrics.json');seal=read(src/'seal.json')
    lock=read(D/'test_lock.json');frozen=read(D/'frozen.json')
    for k,h in seal.items():require(sha(src/k)==h,'prediction seal '+k)
    for k,h in {**frozen['files'],**lock['files']}.items():
        with (ROOT/k).open('rb') as f:
            require(hashlib.file_digest(f,'sha256').hexdigest()==h,'hash '+k)
    gold=read(D/'blind/gold.json')
    tasks=read(D/'blind/office_key.json');pages=read(D/'blind/pages.json')
    label=read(D/'blind/input.json')
    require(len(label)==len(gold) and len(tasks)==len(pages)==8,'scope')
    require(len([r for r in gold if r['kind']!='dense'])>=120,'real count')
    require(all(set(x)=={'image','q'} for x in label),'no hints')
    for arm in ('v22','v23'):
        answers=read(src/(arm+'.json'))
        for name,rule in [('public',lambda x:x['kind']!='dense'),('complex',lambda x:x['kind']!='dense' and '/' in x['col']),('dense',lambda x:x['kind']=='dense')]:
            rows=[i for i,r in enumerate(gold) if rule(r)]
            first=[number(answers['first'][i]) for i in rows]
            refs=[number(gold[i]['answer']) for i in rows]
            before={j for j,v in enumerate(first) if v==refs[j]}
            g=m[name][arm]
            require(len(before)==g['first'] and len(rows)==m[name]['n'],'first')
            for k in ['same','high_direct','high_check']:
                after=set()
                for j,i in enumerate(rows):
                    s=answers[k][i].strip()
                    if k=='high_direct':v=number(s)
                    elif s=='留':v=first[j]
                    else:v=number(s.removeprefix('改'))
                    if v==refs[j]:after.add(j)
                a=g[k]
                require((len(after),len(after-before),len(before-after))==(a['correct'],a['fixed'],a['spoiled']),'repair counts')
        passed=missed=held=0
        for name,key in tasks.items():
            wb=load_workbook(out/(arm+'-'+name+'.xlsx'))
            w=wb.active
            origin=pages[name]
            page=key[0]['page']
            ok=w['A2'].hyperlink.target==origin['url']+'#page='+str(page) and origin['sha'] in w['A9'].value
            ok=ok and key[0]['title'] in w['A1'].value and key[0]['year'] in w['A1'].value
            ok=ok and w['B3'].value==key[0]['col']
            hits=0
            for i,r in enumerate(key,4):
                flag=w.cell(i,5).value=='待复核'
                good=(ok and w.cell(i,1).value==r['row'] and w.cell(i,3).value==r['unit']
                      and w.cell(i,6).value==page and number(w.cell(i,2).value)==number(r['answer']))
                missed+=not flag and not good;held+=flag;hits+=good and not flag
            if hits==3:
                require(w['B7'].value=='=IF(COUNT(B4:B5)=2,B4-B5,"待复核")','formula')
                require(Decimal(str(w['B4'].value))-Decimal(str(w['B5'].value))==Decimal(number(key[0]['answer']))-Decimal(number(key[1]['answer'])),'delta')
                passed+=1
            wb.close()
        x=m['office'][arm]
        require((x['passed'],x['review'],x['escaped'])==(passed,held,missed),'workbook scores')
    regression=read(ROOT/'training/v21/blind/tasks.json')
    require(len(regression)==120,'unexpected regression length')
    for arm in ('v22','v23'):
        pred=read(src/(arm+'-regression.json'))
        score=sum(number(r['answer'])==number(a) for r,a in zip(regression,pred,strict=True))
        require(m['regression'][arm]==score,'regression mismatch')
    audit=lock['audit']
    train=read(D/'train/gold.json')
    sources=collections.Counter(r['source'] for r in train)
    modes=collections.Counter(item['mode'] for p in read(D/'train/packs.json') for item in p['qa'])
    result=dict(selection=read(D/'selection.json'),prompt_probe=read(D/'review_probe/history.json'),refine=read(D/'refine/settings.json'),
                runs={r:read(D/r/'done.json') for r in ['comparison','full','refine','numeric']},
                sources=sources,modes=modes,pilot=read(D/'pilot/mask.json'),
                audit=dict(audit,near=len(audit['near'])),pages=sum(len(c['pages']) for c in pages.values()),
                frozen=frozen['time'],sealed=lock['time'],checks=dict(workbooks=16,answers=len(gold)*2*4,regression=len(regression)*2),
                hashes={p.name:sha(p) for p in [D/'frozen.json',D/'test_lock.json',src/'seal.json',out/'metrics.json',O/'adapter/adapter_model.safetensors']})
    save(out/'integrity.json',result)
    print('verified',result['checks'],result['audit'])
if __name__=='__main__':check()
