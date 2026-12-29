"""Run with document Python, isolated from GPU environment."""
from pathlib import Path
import sys, json, hashlib
from PIL import Image, ImageDraw
import pypdfium2 as pdf
D=Path('training/v22')
def load(f):return json.loads(Path(f).read_text('utf8'))
def save(f,x):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps(x,ensure_ascii=False,indent=1),'utf8')
def page_image(page,side):
    bitmap=page.render(scale=side/max(page.get_size()))
    im=bitmap.to_pil().convert('RGB')
    bitmap.close()
    return im
def inventory():
    for f in sorted((D/'public').glob('*.pdf')):
        doc=pdf.PdfDocument(f)
        flags=[]
        for i in range(min(60,len(doc))):
            p=doc[i]
            flags.append('T' if p.get_textpage().count_chars()>40 else 'I')
            p.close()
        print(f.stem,len(doc),''.join(flags))
        doc.close()
def preview(file,pages):
    doc=pdf.PdfDocument(file)
    pages=pages or list(range(1,min(24,len(doc))+1))
    if len(pages)==1:
        page_image(doc[pages[0]-1],1400).save(D/f'{file.stem}-{pages[0]}.png')
        return
    canvas=Image.new('RGB',(5*166,((len(pages)+4)//5)*184),'#dddddd')
    for i,n in enumerate(pages):
        page=doc[n-1]
        im=page_image(page,162)
        page.close()
        x=i%5*166;y=i//5*184
        canvas.paste(im,(x,y+16))
        ImageDraw.Draw(canvas).text((x,y),str(n),fill='black')
    canvas.save(D/(file.stem+'.jpg'))
if __name__=='__main__':
    if sys.argv[1]=='inventory':inventory()
    elif sys.argv[1]=='view':
        for name in sys.argv[2:]:
            k,*pages=name.split(':')
            preview(D/'public'/(k+'.pdf'),[int(n) for n in pages])
