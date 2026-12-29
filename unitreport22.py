"""Separate, post-blind audit of additional review flags. Does not change first-run results."""
from v22.core import *
def main():
    folder=D/'unit-replay'
    for f,h in read(folder/'seal.json').items():require(sha(folder/f)==h,'replay drift')
    results={}
    for arm in ['v21','v22']:
        score=read(O/'first'/(arm+'-office.json'))
        traces=read(folder/(arm+'.json'))
        raw=read(D/'first'/(arm+'-office.json'))[:-1]
        review=escapes=passed=0;docs=[]
        for t,src,r in zip(traces,raw,score['details'],strict=True):
            assert t['job']==src['job'] and t['unit']==src['unit'] and t['page']==src['page']
            flags=[]
            for v,x,y in zip(t['values'],src['values'],r['read'],strict=True):
                assert v['raw']==x['raw'] and v['again']==x['again']
                flags.append(v['review'])
                review+=int(v['review'])
                escapes+=int(not v['review'] and not (y and r['unit_ok'] and r['page_ok'] and r['source_ok']))
            passed+=int(r['passed'] and not any(flags))
            docs.append(dict(doc=r['doc'],unit=t['unit'],header=t.get('header_unit'),review=flags))
        results[arm]=dict(passed=passed,review=review,accepted=score['cells']-review,escaped=escapes,details=docs)
        print(arm,passed,review,score['cells']-review,escapes)
    save(O/'unit-replay.json',results)
if __name__=='__main__':main()
