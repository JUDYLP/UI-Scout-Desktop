"""Independent artifact checks after scoring, without loading any GPU weights."""
from pathlib import Path
from decimal import Decimal
from collections import Counter
import sys,csv,hashlib,json,re
from PIL import Image
from openpyxl import load_workbook
sys.path.insert(0,str(Path.cwd()))
from v22.core import D,O,ROOT,sha,read,save,require
def decoded(path):
    with Image.open(path) as im:
        return hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
def parse(v):
    s=str(v).strip().replace('−','-').replace('，',',').replace('％','%')
    if s=='空':return '空'
    s=s.strip('%').strip()
    if not re.fullmatch(r'[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?|[+-]?\.\d+',s):return None
    return Decimal(s.replace(',',''))
def check(split,run):
    dest=O/run;folder=D/split
    labels=read(folder/'gold.json')+read(folder/'extra.json')
    assert len(set((x['image'],x['q']) for x in labels))==len(labels)
    for f,h in read(D/run/'seal.json').items():require(sha(D/run/f)==h,f)
    source=read(folder/'pages.json')
    for meta in source.values():
        assert sha(D/'public'/meta['file'])==meta['sha']
    images={x['image']:source[x['doc']]['pages'][x['page']-1]['image'] for x in labels if x['doc'] in source}
    for im,path in images.items():assert decoded(D/im)==decoded(D/path)
    train_hashes={decoded(D/r) for f in ['images','extra_images'] for r in read(D/'train'/(f+'.json'))}
    dev_hashes={decoded(D/r) for f in ['images','extra_images'] for r in read(D/'dev'/(f+'.json'))}
    current={decoded(D/r) for f in ['images','extra_images'] for r in read(folder/(f+'.json'))}
    assert not train_hashes & current and (split=='dev' or not dev_hashes & current)
    score=read(dest/'metrics.json')
    data=list(csv.DictReader((dest/'answers.csv').open(encoding='utf-8-sig')))
    assert len(data)==len(labels)
    answer_check={}
    for model in ['v21','v22','base']:
        preds=read(D/run/(model+'.json'))
        for series in ['first','second']:
            key=model+('_check' if series=='second' else '')+'_ok'
            for r,x,guess in zip(data,labels,preds[series],strict=True):
                assert (parse(guess)==parse(x['answer']))==(r[key]=='True')
            n=sum(r[key]=='True' and r['doc'] in source for r in data)
            assert n==score['public'][model][series]
            answer_check[model+'_'+series]=n
    total=0;passed={}
    for model in ['v21','v22']:
        trace=read(D/run/(model+'-office.json'))
        keys=read(folder/'office_key.json')
        rows=read(dest/(model+'-readback.json'))
        checked=[]
        for j,t,b in zip(read(folder/'jobs.json')[:-1],trace[:-1],rows,strict=True):
            name=j['doc'];refs=keys[name]
            path=dest/b['file']; assert sha(path)==b['hash']
            w=load_workbook(path);s=w.active
            assert s['B7'].data_type=='f' and s['B7'].value=='=IF(COUNT(B4:B5)=2,B4-B5,"待复核")'
            assert source[name]['sha'] in s['A9'].value and source[name]['file'] in s['A2'].value
            assert s['A2'].hyperlink.target.startswith(source[name]['url'])
            assert j['title'] in s['A1'].value and j['version'] in s['A1'].value and s['B3'].value==j['col']
            ok=t['page']==refs[0]['page']
            for i,(value,g) in enumerate(zip(t['values'],refs,strict=True),4):
                assert s[f'A{i}'].value==g['row'] and s[f'F{i}'].value==t['page']
                assert parse(s[f'B{i}'].value)==parse(value['raw'])
                assert value['review']==(s[f'E{i}'].value=='待复核')
                ok &= parse(s[f'B{i}'].value)==parse(g['answer']) and s[f'C{i}'].value==g['unit'] and not value['review']
            checked.append(ok);w.close();total+=1
        assert checked==[r['passed'] for r in read(dest/(model+'-office.json'))['details']]
        passed[model]=sum(checked)
    report=dict(questions=len(data),matched_pages=len(images),document_pages=sum(len(d['pages']) for d in source.values()),training_pixel_overlap=0,public_answer_check=answer_check,workbooks=total,passed=passed)
    save(dest/'integrity.json',report);print(report)
if __name__=='__main__':check(*sys.argv[1:])
