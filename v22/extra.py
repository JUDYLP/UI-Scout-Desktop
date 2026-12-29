"""Stress supplement and training-only hard negatives."""
import sys, random
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from v22.data import grid, D, page_image,save,load,pdf,ask,check,sha,number,real
import pdfplumber
def additional():
    out=[]
    for key,page,offset,cols in [('g01',26,1,[(1,2),(1,3),(1,4)]),('g04',11,3,[(1,2)]),('g04',17,3,[(1,2),(1,3),(1,4)]),('g04',19,2,[(1,2),(4,5)])]:
        path=D/'public'/(key+'.pdf')
        doc=pdf.PdfDocument(path)
        name=f'train/add-{key}-{page}.png'
        page_image(doc[page-1],1400).save(D/name)
        doc.close()
        with pdfplumber.open(path) as f:
            table=f.pages[page-1].find_table()
            records=table.extract()
            for idx,row in enumerate(records[offset:],offset):
                for left,right in cols:
                    label=(row[left] or '').replace('\n','')
                    v=number(row[right])
                    if not label or v is None:continue
                    if sum(z[left]==row[left] for z in records)>1:label=(row[left-1] or '')+label
                    col=(records[int(page in (17,19))][right] or '').replace('\n','')
                    if page in (17,19):col=('本年支出' if page==17 else '人员经费' if left==1 else '公用经费')+'/'+col
                    out.append(dict(doc=key,page=page,image=name,row=label,col=col,unit='元' if key=='g01' else '万元',q=ask(label,col),answer=v,raw=row[right],kind='digital',box_pdf=table.rows[idx].cells[right],label='weak_pdf'))
    return out
def supplement(split):
    dest=D/split
    assert not (dest/'extra.json').exists()
    rng=random.Random({'train':22781,'dev':22428,'blind':22145}[split])
    rows=[]
    for i in range(dict(train=24,dev=4,blind=4)[split]):
        name=f'{split}/dense{i}.png'
        im,records=grid(split,i,rng,dense=True)
        im.save(D/name)
        for r in rng.sample(records,dict(train=6,dev=6,blind=10)[split]):
            rows.append(dict(r,image=name,kind='dense',doc=split+'-dense-'+str(i),q=ask(r['row'],r['col'])))
    if split=='dev':
        for r in real('dev',[['g20',7,'主要指标完成情况','亿元','2019','1-10月','地区生产总值 666.60|一般公共预算收入 64.04|一般公共预算支出 35.00|规模以上工业总产值 313.35|高新技术产业产值 203.68|工业应税销售收入 389.28']]):
            rows.append(dict(r,q=ask(r['row'],r['col'])))
    if split=='train':
        rows+=additional()
        for x in list(rows):
            if rng.random()<.4:
                opts=[r for r in rows if r['image']==x['image'] and r['answer']!=x['answer']]
                guess=rng.choice(opts)['answer'] if opts and rng.random()<.7 else x['answer']
                rows.append(dict(x,mode='recheck',q=check(x['q'],guess)))
        rows+=rng.sample([r for r in load(dest/'samples.json') if r['kind']=='v21_train'],48)
    save(dest/'extra.json',rows)
    save(dest/'extra_input.json',[dict(q=r['q'],image=r['image']) for r in rows])
    save(dest/'extra_images.json',{n:sha(D/n) for n in sorted({r['image'] for r in rows})})
    print(split,len(rows))
if __name__=='__main__':
    for split in sys.argv[1:]:supplement(split)
