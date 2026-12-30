"""Opt-in offline v23 reader. Never changes desktop defaults."""
from v23.common import *
import argparse,sys,subprocess,os,json
from pathlib import Path
from datetime import datetime
def main():
    p=argparse.ArgumentParser(description='本地中文表格视觉读数。直接传图片或 PDF。')
    p.add_argument('file',type=Path)
    p.add_argument('--row',action='append',required=True,help='合并行用 /，整文件模式传三次')
    p.add_argument('--col',required=True,help='父表头/子表头')
    p.add_argument('--page',type=int,help='指定 PDF 页码则跳过找表，只执行直读和同图核对')
    p.add_argument('--title',help='整文件模式需要目标表名')
    p.add_argument('--version',default='未注明')
    p.add_argument('--v22',action='store_true')
    args=p.parse_args()
    file=args.file.resolve(strict=True)
    pdf=file.suffix.lower()=='.pdf'
    whole=pdf and args.page is None
    if whole and (not args.title or len(args.row)!=3):p.error('整文件模式请给 --title 和三个 --row')
    if args.page is not None and (args.page<=0 or not pdf):p.error('仅 PDF 可指定正页码')
    if any(x.lstrip().startswith(('=','+','-','@')) for x in args.row+[args.col,args.title or '']):p.error('行列名不可用公式开头')
    out=D/'local'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    out.mkdir(exist_ok=False,parents=True)
    arm='v22' if args.v22 else 'v23'
    path=PARENT if args.v22 else O/'adapter'
    require(sha(path/'adapter_model.safetensors')==read(path/'run.json')['best']['hash'],'weight mismatch')
    job=dict(doc='local',rows=args.row,col=args.col,title=args.title,version=args.version)
    save(out/'request.json',dict(file=str(file),page=args.page,job=job,arm=arm))
    def doc(op):
        runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
        subprocess.run([os.environ.get('SCOUT_DOC_PY',str(runtime)),'-I','-B','-X','utf8',str(ROOT/'v22/localdoc.py'),op,str(out)],cwd=ROOT,check=True)
    if pdf:doc('render')
    from v23.net import setup
    from v23.reader import read_batch
    model=setup(path)
    if whole:
        from v23.office import single
        trace=single(model,arm,job,read(out/'source.json'),out)
        save(out/'trace.json',trace)
        if trace['page']:doc('xlsx')
        else:print('未定位目标表，已停止写表。')
    else:
        image=str(out/'page.png') if pdf else str(file)
        items=[dict(image=image,q=ask(row,args.col)) for row in args.row]
        first=read_batch(model,items,960)
        prompt=review_prompt()
        check=read_batch(model,[dict(r,q=prompt(r['q'],g)) for r,g in zip(items,first,strict=True)],960)
        trace=[]
        for row,a,b in zip(args.row,first,check,strict=True):
            action,value=decision(b,a)
            trace.append(dict(row=row,first=a,recheck=b,action=action,proposal=value,review=action!='keep'))
        save(out/'trace.json',trace)
    print(json.dumps(trace,ensure_ascii=False,indent=2));print(out)
if __name__=='__main__':main()
