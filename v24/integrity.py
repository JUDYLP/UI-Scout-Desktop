"""Hash-only denylist and inventory. No evaluation labels enter training."""
from .core import *
from PIL import Image
from collections import Counter
def inventory():
    deny={sha(D/'dev.png')}
    out={}
    dims=[]
    for p in sorted((D/'pro/annotations').glob('*.json')):
        for r in json.loads(p.read_bytes()):
            path=D/'pro/images'/r['img_filename'].removeprefix('images/')
            with Image.open(path) as im:
                if list(im.size)!=r['img_size']:dims.append(path.name)
                im.verify()
            out[path.relative_to(D).as_posix()]=sha(path)
    assert len(out)==1581
    save(D/'pro-sha256.json',out)
    deny.update(out.values())
    sets={'pro':set(out.values())}
    for name in ('v2','venus'):
        sets[name]={q['digest'] for q in json.loads((D/name/'questions.json').read_bytes())}
        deny.update(sets[name])
    save(D/'exclude.json',sorted(deny))
    save(R/'integrity.json',dict(pro=len(out),unique_files=len(set(out.values())),wrong_size=dims,
          shared={a+'/'+b:len(sets[a]&sets[b]) for a in sets for b in sets if a<b},dev_overlap=sha(D/'dev.png') in set.union(*sets.values()),
          exclusion_count=len(deny),inventory=sha(D/'pro-sha256.json'),exclusion_sha=sha(D/'exclude.json')))
if __name__=='__main__':inventory()
