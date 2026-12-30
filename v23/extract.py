"""Extract weak labels from TRAIN only. Table reconstruction is never used at inference."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from v23.common import *
from v22.doc import pdf,page_image
import pdfplumber
ranges={6:(8,16),7:(7,19),10:(5,12),11:(1,6),13:(3,5),19:(7,15),22:(6,14),26:(9,21),28:(9,35),33:(11,28),36:(9,18),40:(25,57),42:(22,57)}
def extract():
    dest=D/'weak';dest.mkdir(exist_ok=True)
    for k,(a,b) in ranges.items():
        key=f'p{k:02d}'
        require(key in read('v23/split.json')['train'],'not training')
        f=D/'public'/(key+'.pdf')
        result={}
        with pdfplumber.open(f) as doc:
            for n in range(a,min(b,len(doc.pages))+1):
                page=doc.pages[n-1]
                for t in page.find_tables():
                    cells=[[re.sub(r'\s+','',s or '') for s in r] for r in t.extract()]
                    if len(cells)<4:continue
                    if sum(number(c) is not None for row in cells for c in row)<6:continue
                    if str(n) not in result or len(cells)>len(result[str(n)]):
                        result[str(n)]=cells
                page.close()
        save(dest/(key+'.json'),result)
        print(key,[(i,len(r),len(r[0])) for i,r in result.items()])
if __name__=='__main__':extract()
