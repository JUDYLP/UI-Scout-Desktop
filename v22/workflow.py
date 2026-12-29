"""Office task preparation and XLSX round-trip. Document runtime only."""
from pathlib import Path
import sys,hashlib,time
from decimal import Decimal
sys.path.insert(0,str(Path.cwd()))
from v22.doc import pdf,page_image
from v22.core import D,O,read,save,sha,number,require

def prepare(split):
    dest=D/split
    labels=read(dest/'gold.json')+read(dest/'extra.json')
    jobs=[];key={}
    for doc in read('v22/split.json')[split]:
        actual=[x for x in labels if x['doc']==doc]
        if not actual:continue
        first=actual[0]
        items=[x for x in actual if x['page']==first['page'] and x['col']==first['col'] and x['answer']!='空'][:3]
        require(len(items)==3,'need three values '+doc)
        rows=[x['row'] for x in items]
        key[doc]=items
        job=dict(doc=doc,title=first['title'],version=first['year'],rows=rows,col=first['col'])
        job['task']=f"从{job['version']}版《{job['title']}》提取{'、'.join(rows)}的{job['col']}，写明单位及来源页，求第一项减第二项。"
        jobs.append(job)
    missing=dict(jobs[0],doc=jobs[0]['doc'],title='国际航线货物周转统计明细表',col='周转量',rows=['南线','北线','西线'],negative=True,task='查找国际航线货物周转统计明细表，缺表请停止。')
    save(dest/'jobs.json',jobs+[missing])
    save(dest/'office_key.json',key)
def render(split):
    dest=D/split
    cards={}
    sources={x['file']:x for x in read(D/'public/fetch.json')}
    for job in read(dest/'jobs.json'):
        k=job['doc']
        if k in cards:continue
        f=D/'public'/(k+'.pdf')
        source=sources[f.name];require(sha(f)==source['sha'],'wrong source')
        out=dest/'pages'/k;out.mkdir(parents=True,exist_ok=False)
        doc=pdf.PdfDocument(f)
        pages=[]
        for i in range(len(doc)):
            p=doc[i];im=page_image(p,1400);p.close()
            path=out/f'{i+1:04d}.png'
            im.save(path,compress_level=1)
            pages.append(dict(image=path.relative_to(D).as_posix(),page=i+1,hash=sha(path)))
        cards[k]=dict(file=f.name,url=source['url'],sha=source['sha'],pages=pages)
        print(k,len(pages));doc.close()
    save(dest/'pages.json',cards)
def book(path,job,source,trace):
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    wb=Workbook();ws=wb.active;ws.title='读数复核'
    ws.sheet_view.showGridLines=False
    def banner(row,text,color='164457'):
        ws.merge_cells(start_row=row,end_row=row,start_column=1,end_column=6)
        c=ws.cell(row,1,text);c.font=Font(name='微软雅黑',size=12,bold=True,color='FFFFFF')
        c.fill=PatternFill('solid',fgColor=color);c.alignment=Alignment(vertical='center',indent=1)
        ws.row_dimensions[row].height=28
    banner(1,job['title']+'   /   '+job['version']+'   ·   '+trace['arm'])
    banner(2,'来源  '+source['file']+'     PDF 页码  '+str(trace['page'] or '未定位')+'     点击查看原文','176F70')
    ws['A2'].hyperlink=source['url']+('#page='+str(trace['page']) if trace['page'] else '')
    ws.append(['项目',job['col'],'表中单位','换图复读','状态','位置'])
    for i,r in enumerate(trace['values']):
        v=number(r['raw'])
        ws.append([job['rows'][i],float(v) if v not in ('空',None) else v,trace['unit'] or '未识别',r['again'] or '未读','待复核' if r['review'] else '两次一致',trace['page']])
        for col in [3,4]:
            ws.cell(i+4,col).data_type='s'
    ws['A7']='第一项减第二项'
    ws['B7']='=IF(COUNT(B4:B5)=2,B4-B5,"待复核")'
    for row in range(3,8):
        ws.row_dimensions[row].height=32
        for c in ws[row]:
            c.font=Font(name='微软雅黑',size=10,bold=row in (3,7),color='103D53' if row in (3,7) else '233545')
            c.fill=PatternFill('solid',fgColor='D4E8ED' if row in (3,7) else 'FFE5BF' if c.value=='待复核' else 'F3F8FA' if row%2==0 else 'FFFFFF')
            c.alignment=Alignment(wrap_text=True,vertical='center',horizontal='right' if c.column in (2,4) else 'left')
    for j,w in enumerate([36,28,18,24,16,12],1):ws.column_dimensions[get_column_letter(j)].width=w
    banner(9,'原件 SHA-256    '+source['sha'],'455F70')
    banner(10,'两次一致仍可能出错。年份或版次取自任务说明，金额沿用原表单位。','455F70')
    ws.freeze_panes='B4';wb.save(path);wb.close()
    w=load_workbook(path);s=w.active
    values=[s.cell(i,2).value for i in range(4,7)]
    valid=all(isinstance(v,(int,float)) for v in values)
    delta=str(Decimal(str(values[0]))-Decimal(str(values[1]))) if valid else None
    back=dict(file=path.name,hash=sha(path),values=values,unit=s['C4'].value,page=s['F4'].value,delta=delta,
              formula=s['B7'].value,source=s['A2'].hyperlink.target,header=s['A1'].value,
              digest=s['A9'].value,rows=[s.cell(i,1).value for i in range(4,7)],column=s['B3'].value,
              review=[s.cell(i,5).value=='待复核' for i in range(4,7)])
    w.close();return back
def export(split,run):
    dest=D/split;out=O/run;out.mkdir(parents=True,exist_ok=False)
    cards=read(dest/'pages.json')
    for arm in ['v21','v22']:
        traces=read(D/run/(arm+'-office.json'))
        records=[]
        for job,t in zip(read(dest/'jobs.json'),traces,strict=True):
            if job.get('negative'):continue
            records.append(book(out/(arm+'-'+job['doc']+'.xlsx'),job,cards[job['doc']],t))
        save(out/(arm+'-readback.json'),records)
if __name__=='__main__':
    cmd,split,*args=sys.argv[1:]
    if cmd=='prepare':prepare(split);render(split)
    elif cmd=='export':export(split,args[0])
