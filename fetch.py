import hashlib,json,subprocess,sys,urllib.request,concurrent.futures
from pathlib import Path
def download(ver):
 p=Path(__file__).resolve().parent/'models'/ver
 m=json.loads((p/'manifest.json').read_text(encoding='utf8'))
 base,rev=m['base'],m['revision']
 d=p/'base';d.mkdir(exist_ok=True)
 with urllib.request.urlopen(f'https://huggingface.co/api/models/{base}/revision/{rev}?blobs=true',timeout=45) as r:files=json.load(r)['siblings']
 def get(f):
  name=f['rfilename']
  if '/' in name or not name.endswith(('.json','.safetensors','.txt')):return
  target=d/name;tmp=d/(name+'.part')
  if not target.exists():
   url=f'https://huggingface.co/{base}/resolve/{rev}/{name}'
   subprocess.run(['curl.exe','--fail','--location','--silent','--show-error','--retry','3','--connect-timeout','30','--speed-time','70','--speed-limit','1024','-C','-','-o',str(tmp),url],check=True)
   assert tmp.stat().st_size==f['size']
   if f.get('lfs'):
    with tmp.open('rb') as h:assert hashlib.file_digest(h,'sha256').hexdigest()==f['lfs']['sha256']
   tmp.rename(target)
  print(ver,name,target.stat().st_size,flush=True)
 with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(get,files))
 (d/'READY').write_text(rev)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(download,sys.argv[1:] or ['v3','v1']))

