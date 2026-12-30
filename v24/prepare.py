"""Optional fresh checkout bootstrap. Run from the repository root."""
from .fetch import *
import shutil
from .core import sha
def fetch_once(name,url,digest=None):
    p=D/name
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        tmp=p.with_suffix(p.suffix+'.part')
        subprocess.run(['curl.exe' if sys.platform=='win32' else 'curl','-q','-fsSL','--proto','=https','--retry','3','-C','-',url,'-o',str(tmp)],check=True)
        if digest and sha(tmp)!=digest:raise ValueError(tmp)
        tmp.replace(p)
    if digest and sha(p)!=digest:raise ValueError(p)
    return p
def bootstrap():
    for label,repo,rev in [('pro','likaixin/ScreenSpot-Pro',REV),('v2','OS-Copilot/ScreenSpot-v2','5efbb1f1b5463a575f2eb7bc30fe29e49c15f93c'),('venus','inclusionAI/VenusBench-GD','7e5714566f912203c9989b06ef4c08bdf913e3fa')]:
        p=fetch_once('hf-'+label,'https://huggingface.co/api/datasets/'+repo+'/revision/'+rev+'?blobs=true')
        meta=json.loads(p.read_bytes())
        assert meta['sha']==rev
        url='https://huggingface.co/datasets/'+repo+'/resolve/'+rev+'/'
        if label=='v2':
            for f in meta['siblings']:
                n=f['rfilename']
                if n.endswith(('.json','.zip')):fetch_once('v2/'+n,url+n,f.get('lfs',{}).get('sha256'))
        if label=='venus':
            name='instruction/element_grounding.json'
            fetch_once('venus/'+name,url+name)
            from .secondary import download
            download()
    m='iic/GUI-Owl-1.5-2B-Instruct'
    meta=json.loads(fetch_once('ms-model','https://www.modelscope.cn/api/v1/models/'+m+'/repo/files?Recursive=true&Revision=master').read_bytes())
    for f in meta['Data']['Files']:
        n=f['Name']
        if not n.endswith(('.json','.txt','.safetensors')):continue
        assert Path(n).name==n
        digest=f['Sha256']
        if n=='model.safetensors':assert digest=='f6847dd4ded9506962f75dbc254346d16bb8173fec3a16b31088ded0eb439186'
        fetch_once('owl/'+n,'https://www.modelscope.cn/models/'+m+'/resolve/master/'+n,digest)
    fetch_once('owl-reference.txt','https://raw.githubusercontent.com/X-PLUG/MobileAgent/89f32f36745ec3cb2d5b9ad85d617060d4343c41/Mobile-Agent-v3.5/grounding_and_kb/eval_grounding_benchmarks.py','1da555ab0803b3f536b5c77729befccf21e130975d806db7d04c5a8a58d9fe96')
    subprocess.run([sys.executable,'-m','v24.fetch','pro'],check=True)
    if any(x[1] for x in json.loads((D/'fetch-pro.json').read_bytes())):raise RuntimeError('incomplete Pro')
if __name__=='__main__':bootstrap()
