"""Page contacts for label review. No scores or model answers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from v22.doc import pdf,page_image,Image,ImageDraw
from v23.common import D
from v22.core import read,require
def examine(doc,page=None,side=1120,rotate=0):
    if doc in read('v23/split.json')['blind']:require((D/'frozen.json').exists(),'freeze first')
    stage=D/'review';stage.mkdir(exist_ok=True)
    file=pdf.PdfDocument(D/'public'/(doc+'.pdf'))
    if page is None:
        w=108;h=124;n=10
        canvas=Image.new('RGB',(w*n,h*((len(file)+n-1)//n)),'#ddd')
        dr=ImageDraw.Draw(canvas)
        for i in range(len(file)):
            p=file[i]
            im=page_image(p,106);p.close()
            x=(i%n)*w;y=h*(i//n)
            dr.text((x,y),str(i+1),fill='black')
            canvas.paste(im,(x,y+14))
        canvas.save(stage/(doc+'.jpg'),quality=89)
    else:
        page_image(file[page-1],side).rotate(rotate,expand=True).save(stage/f'{doc}-{page}.png')
    file.close()
for name in sys.argv[1:]:
    doc,*items=name.split(':')
    examine(doc,*map(int,items))
