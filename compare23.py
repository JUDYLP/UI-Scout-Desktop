"""Optional post-evaluation comparison. Two independent first reads, no automatic choice."""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from v23.common import D,O,ROOT,sha,read,save,require,number,ask

def compare(row,a,b):
    x,y=number(a),number(b)
    if x is None or y is None:status='无法解析，请核对原件'
    elif x!=y:status='读数冲突，请核对原件'
    elif x=='空':status='均为空，请确认是否漏读'
    else:status='两次读数一致，仍需核对'
    return dict(row=row,standard=a,high=b,status=status)

def render(file,page,out):
    if file.suffix.lower()!='.pdf':return file
    runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    code="""import sys,pypdfium2
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from v22.doc import page_image
doc=pypdfium2.PdfDocument(sys.argv[1])
try:
    p=doc[int(sys.argv[2])-1]
    page_image(p,1600).save(sys.argv[3])
finally:
    doc.close()
"""
    path=out/'page.png'
    subprocess.run([os.environ.get('SCOUT_DOC_PY',str(runtime)),'-I','-B','-X','utf8','-c',code,
                    str(file),str(page),str(path)],cwd=ROOT,check=True)
    return path

def main():
    p=argparse.ArgumentParser(description='从同一页独立读取两次，列出不同分辨率下的原始值。')
    p.add_argument('file',type=Path)
    p.add_argument('--page',type=int,help='PDF 物理页码，从 1 开始')
    p.add_argument('--row',action='append',required=True,help='可重复，行路径用 / 分隔')
    p.add_argument('--col',required=True,help='父表头/子表头')
    args=p.parse_args()
    path=args.file.resolve(strict=True)
    if (path.suffix.lower()=='.pdf')!=(args.page is not None) or (args.page is not None and args.page<1):
        p.error('PDF 必须指定正页码，图片无需 --page')
    adapter=O/'adapter'
    digest=sha(adapter/'adapter_model.safetensors')
    require(digest==read(adapter/'run.json')['best']['hash'],'weight mismatch')
    out=D/'local'/datetime.now().strftime('compare-%Y%m%d-%H%M%S-%f')
    out.mkdir(parents=True)
    image=render(path,args.page,out)
    from v23.reader import read_batch
    from v23.net import setup
    model=setup(adapter)
    entries=[dict(image=str(image),q=ask(r,args.col)) for r in args.row]
    a=read_batch(model,entries,960)
    b=read_batch(model,entries,1400)
    records=[compare(*v) for v in zip(args.row,a,b,strict=True)]
    trace=dict(file=str(path),source_sha256=sha(path),page=args.page,col=args.col,model=digest,
               max_edge=[960,1400],values=records)
    save(out/'comparison.json',trace)
    print(json.dumps(records,ensure_ascii=False,indent=2));print(out)

if __name__=='__main__':main()
