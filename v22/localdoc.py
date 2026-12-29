from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from v22.workflow import pdf,page_image,book,save,read,sha
def main(op,folder):
    dest=Path(folder);req=read(dest/'request.json')
    path=Path(req['file'])
    if op=='render':
        doc=pdf.PdfDocument(path)
        if req['page']:
            page_image(doc[req['page']-1],1400).save(dest/'page.png')
        else:
            pages=[]
            for i in range(len(doc)):
                p=doc[i];out=dest/f'{i+1}.png'
                page_image(p,1400).save(out);p.close()
                pages.append(dict(image=str(out),page=i+1,hash=sha(out)))
            save(dest/'source.json',dict(file=path.name,url=path.as_uri(),sha=sha(path),pages=pages))
        doc.close()
    elif op=='xlsx':
        save(dest/'readback.json',book(dest/'result.xlsx',req['job'],read(dest/'source.json'),read(dest/'trace.json')))
if __name__=='__main__':main(*sys.argv[1:])
