"""Opt-in offline v22 reader. Never changes desktop defaults."""
from v22.core import *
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
    p.add_argument('--v21',action='store_true')
    args=p.parse_args()
    file=args.file.resolve(strict=True)
    pdf=file.suffix.lower()=='.pdf'
    whole=pdf and args.page is None
    if whole and (not args.title or len(args.row)!=3):p.error('整文件模式请给 --title 和三个 --row')
    if args.page is not None and (args.page<=0 or not pdf):p.error('仅 PDF 可指定正页码')
    if any(x.lstrip().startswith(('=','+','-','@')) for x in args.row+[args.col]):p.error('行列名不可用公式开头')
    out=D/'local'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    out.mkdir(exist_ok=False,parents=True)
    arm='v21' if args.v21 else 'v22'
    path=PARENT if args.v21 else O/'adapter'
    if not args.v21:require(sha(path/'adapter_model.safetensors')==read(path/'run.json')['best']['hash'],'weight mismatch')
    job=dict(doc='local',rows=args.row,col=args.col,title=args.title,version=args.version)
    save(out/'request.json',dict(file=str(file),page=args.page,job=job,arm=arm))
    def doc(op):
        runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
        subprocess.run([os.environ.get('SCOUT_DOC_PY',str(runtime)),'-I','-B','-X','utf8',str(ROOT/'v22/localdoc.py'),op,str(out)],cwd=ROOT,check=True)
    if pdf:doc('render')
    from v22.model import setup,both
    model=setup(path)
    if whole:
        from v22.office import single
        trace=single(model,arm,job,read(out/'source.json'),out)
        save(out/'trace.json',trace)
        if trace['page']:doc('xlsx')
        else:print('未定位目标表，已停止写表。')
    else:
        image=str(out/'page.png') if pdf else str(file)
        from v22.audit import decisions
        items=[dict(image=image,q=ask(row,args.col)) for row in args.row]
        values=both(model,items)
        if not args.v21 and (O/'judge').is_dir():
            net=model[1]
            net.load_adapter(str(O/'judge'),adapter_name='judge',is_trainable=False)
            net.set_adapter('judge')
        margins=decisions(model,items,values['first'])
        trace=[dict(row=row,raw=a,recheck=b,review=number(a) is None or number(a)!=number(b)) for row,a,b in zip(args.row,values['first'],values['second'],strict=True)]
        for t,margin in zip(trace,margins,strict=True):
            t.update(change_requested=margin>0,margin=margin,proposal=t['recheck'] if margin>0 else t['raw'])
            if margin>0:t['review']=True
        save(out/'trace.json',trace)
    print(json.dumps(trace,ensure_ascii=False,indent=2));print(out)
if __name__=='__main__':main()
