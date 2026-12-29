"""Download public Chinese PDFs, recording failures and hashes."""
from v21.common import ROOT,read,save,sha,now
from concurrent.futures import ThreadPoolExecutor
import subprocess, re
D=ROOT/'training/v22/public'
def get(pair):
    i,url=pair
    assert re.fullmatch(r'https://[a-zA-Z0-9.-]+\.gov\.cn/[^"\\\s]+\.pdf',url,re.I)
    dest=D/('test.pdf' if i==0 else f'g{i:02d}.pdf')
    rec=dict(url=url,file=dest.name,at=now())
    try:
        if not dest.exists():
            data=subprocess.run(['curl.exe','-q','--proto','=https','--max-filesize','26000000','--max-time','60','--connect-timeout','9','-fsS',url],capture_output=True,check=True).stdout
            if not (data.startswith(b'%PDF') and b'%%EOF' in data[-4096:]):raise ValueError('invalid PDF')
            dest.write_bytes(data)
        rec.update(sha=sha(dest),bytes=dest.stat().st_size)
    except Exception as e:rec['error']=str(e)
    print(i,rec.get('bytes','error'))
    return rec
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:save(D/'fetch.json',list(pool.map(get,enumerate(read('v22/sources.json')))))
