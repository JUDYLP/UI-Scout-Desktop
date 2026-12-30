"""Document runtime. Keep the answer key out of the inference manifests."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from v22.workflow import book,pdf,page_image
from v23.common import *

def prepare(split):
    dest=D/split
    labels=read(dest/'gold.json')
    sources={r['file']:r for r in read(D/'public/fetch.json')}
    jobs=[];key={};cards={}
    for k in read('v23/split.json')[split]:
        if split=='dev' and k=='p18':continue
        actual=[x for x in labels if x['doc']==k]
        first=actual[0]
        items=[x for x in actual if x['page']==first['page'] and x['col']==first['col'] and x['unit']==first['unit'] and x['answer']!='空'][:3]
        require(len(items)==3,'need three values '+k)
        key[k]=items
        jobs.append(dict(doc=k,title=first['title'],version=first['year'],rows=[r['row'] for r in items],col=first['col']))
        f=D/'public'/(k+'.pdf')
        source=sources[f.name];require(sha(f)==source['sha'],'wrong source')
        out=dest/'pages'/k;out.mkdir(parents=True,exist_ok=False)
        doc=pdf.PdfDocument(f)
        pages=[]
        for i in range(len(doc)):
            p=doc[i];im=page_image(p,1600);p.close()
            path=out/f'{i+1:04d}.png'
            im.save(path,compress_level=1)
            pages.append(dict(image=path.relative_to(D).as_posix(),page=i+1,hash=sha(path)))
        cards[k]=dict(file=f.name,url=source['url'],sha=source['sha'],pages=pages)
        print(k,len(pages));doc.close()
    missing=dict(jobs[0],title='国际航线货物周转统计明细表',col='周转量',rows=['南线','北线','西线'],negative=True)
    save(dest/'pages.json',cards)
    save(dest/'jobs.json',jobs+[missing]);save(dest/'office_key.json',key)

def export(split):
    run='first' if split=='blind' else ('trial_numeric' if read(D/'selection.json').get('review')=='numeric' else 'trial')
    dest=D/split;out=O/run;out.mkdir(parents=True,exist_ok=False)
    cards=read(dest/'pages.json')
    for arm in ['v22','v23']:
        traces=read(D/run/(arm+'-office.json'))
        records=[]
        for job,t in zip(read(dest/'jobs.json'),traces,strict=True):
            if job.get('negative'):continue
            records.append(book(out/(arm+'-'+job['doc']+'.xlsx'),job,cards[job['doc']],t))
        save(out/(arm+'-readback.json'),records)

if __name__=='__main__':{'prepare':prepare,'export':export}[sys.argv[1]](sys.argv[2])
