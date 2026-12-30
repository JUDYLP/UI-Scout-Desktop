"""Strict offline scoring with no fallback to a known answer."""
from decimal import Decimal
import sys
from v22.score import csv_out,ratio
from .common import *
ARMS=('v22','v23')
PASSES=('same','high_direct','high_check')

def record(ref,pred):
    a=pred['first']
    out=dict(first=a,first_ok=correct(a,ref))
    for key in PASSES:
        raw=pred[key]
        if key=='high_direct':
            value=raw
            act='invalid' if number(raw) is None else ('keep' if number(raw)==number(a) else 'change')
        else:act,value=decision(raw,a)
        out.update({key:raw,key+'_action':act,key+'_value':value,key+'_ok':correct(value,ref)})
    return out

def summary(rows):
    group=dict(n=len(rows))
    for arm in ARMS:
        p=arm+'_'
        before=[r[p+'first_ok'] for r in rows]
        errors=len(rows)-sum(before)
        arm_stats=dict(first=sum(before),invalid_first=sum(number(r[p+'first']) is None for r in rows))
        for key in PASSES:
            final=[r[p+key+'_ok'] for r in rows]
            actions=[r[p+key+'_action'] for r in rows]
            fixed=sum(not a and b for a,b in zip(before,final))
            spoiled=sum(a and not b for a,b in zip(before,final))
            changed=[number(r[p+key+'_value']) is not None and
                     number(r[p+key+'_value'])!=number(r[p+'first']) for r in rows]
            fixed_from_change=sum(t and not x and y for t,x,y in zip(changed,before,final))
            require(fixed_from_change==fixed,'unexpected correction')
            arm_stats[key]=dict(correct=sum(final),fixed=fixed,errors=errors,spoiled=spoiled,
                                value_changes=sum(changed),
                                changed_errors=sum(t and not x for t,x in zip(changed,before)),
                                wrong_kept=sum(t=='keep' and not x for t,x in zip(actions,before)),
                                wrong_to_wrong=sum(t and not x and not y for t,x,y in zip(changed,before,final)),
                                fix_rate=ratio(fixed,errors),net=fixed-spoiled,
                                changes=actions.count('change'),invalid=actions.count('invalid'),review=actions.count('review'))
        group[arm]=arm_stats
    group.update(gains=sum(r['v23_first_ok'] and not r['v22_first_ok'] for r in rows),
                 losses=sum(r['v22_first_ok'] and not r['v23_first_ok'] for r in rows))
    return group

def office(split,run,arm):
    folder=O/run
    traces=read(D/run/(arm+'-office.json'))
    back=read(folder/(arm+'-readback.json'));key=read(D/split/'office_key.json')
    jobs=read(D/split/'jobs.json');cards=read(D/split/'pages.json')
    require(len(traces)==len(jobs)==len(back)+1 and jobs[-1]['negative'] and traces[-1]['job']==jobs[-1],'job count')
    records=[];flags=[];errors=[]
    for t,b,j in zip(traces[:-1],back,jobs[:-1],strict=True):
        doc=j['doc'];refs=key[doc];card=cards[doc]
        require(t['job']==j and t['arm']==arm and b['hash']==sha(folder/b['file']),'trace mismatch')
        require([v['review'] for v in t['values']]==b['review'] and len(refs)==3,'review mismatch')
        page_ok=b['page']==refs[0]['page']==t['page']
        unit_ok=b['unit']==refs[0]['unit']==t['unit']
        want=Decimal(number(refs[0]['answer']))-Decimal(number(refs[1]['answer']))
        calc_ok=b['delta'] is not None and Decimal(b['delta'])==want and b['formula']=='=IF(COUNT(B4:B5)=2,B4-B5,"待复核")'
        provenance=(b['source']==card['url']+'#page='+str(refs[0]['page']) and card['sha'] in b['digest']
                    and j['version'] in b['header'] and j['title'] in b['header'] and b['rows']==j['rows']
                    and b['column']==j['col'] and b['file']==arm+'-'+doc+'.xlsx')
        cells=[correct(v,r) and correct(w['raw'],r) for v,w,r in zip(b['values'],t['values'],refs,strict=True)]
        flags+=b['review']
        bad=[not (v and unit_ok and page_ok and provenance) for v in cells];errors+=bad
        records.append(dict(doc=doc,page=b['page'],expected_page=refs[0]['page'],page_ok=page_ok,unit=b['unit'],
                            expected_unit=refs[0]['unit'],second_unit=t['second_unit'],unit_ok=unit_ok,read=cells,
                            expected=[r['answer'] for r in refs],actual=b['values'],formula_ok=calc_ok,
                            source_ok=provenance,review=b['review'],passed=not any(bad) and calc_ok and not any(b['review'])))
    missed=sum(e and not f for e,f in zip(errors,flags))
    accepted=len(flags)-sum(flags)
    result=dict(tasks=len(records),passed=sum(r['passed'] for r in records),page_ok=sum(r['page_ok'] for r in records),
                unit_ok=sum(r['unit_ok'] for r in records),missing_rejected=traces[-1]['page'] is None,
                cells=len(flags),numeric_ok=sum(sum(r['read']) for r in records),errors=sum(errors),
                review=sum(flags),accepted=accepted,escaped=missed,review_rate=ratio(sum(flags),len(flags)),
                error_among_accepted=ratio(missed,accepted))
    save(folder/(arm+'-office.json'),dict(result,details=records))
    return result

def gates(result):
    public=result['public'];real=public['v23'];same=real['same'];o=result['office']['v23']
    def test(hits,total,threshold,upper=False):
        if not total:return None
        return hits*100<=threshold*total if upper else hits*100>=threshold*total
    def first(k,n):return test(result[k]['v23']['first'],result[k]['n'],n)
    return dict(public=first('public',90),complex=first('complex',85),dense=first('dense',85),
                regression=result['regression']['v23']>=117,repair=test(same['fixed'],same['errors'],40),
                office=test(o['passed'],o['tasks'],85),escaped=test(o['escaped'],o['accepted'],2,True),
                review=test(o['review'],o['cells'],25,True))

def score(split):
    run='first' if split=='blind' else ('trial_numeric' if read(D/'selection.json').get('review')=='numeric' else 'trial')
    dest=O/run;raw=D/run
    seal=read(raw/'seal.json')
    for name,h in seal.items():require(sha(raw/name)==h,'prediction drift')
    if split=='blind':
        from .lock import verify
        verify(True)
    reports={a:office(split,run,a) for a in ARMS}
    print(reports)
    if split=='dev':return
    result=dict(office=reports)
    old=read(ROOT/'training/v21/blind/tasks.json')
    require(len(old)==120,'regression count')
    predictions={a:read(raw/(a+'-regression.json')) for a in ARMS}
    result['regression']={a:sum(correct(x,r) for x,r in zip(predictions[a],old,strict=True)) for a in ARMS}
    csv_out(dest/'regression.csv',[dict(id=r['id'],row=r['row'],col=r['col'],answer=r['answer'],
            **{a:predictions[a][i] for a in ARMS}) for i,r in enumerate(old)])
    gold=read(D/split/'gold.json')
    outputs={a:read(raw/(a+'.json')) for a in ARMS}
    for x in outputs.values():
        require(all(len(x[k])==len(gold) for k in ('first',)+PASSES),'incomplete')
    rows=[]
    for i,r in enumerate(gold):
        t={k:r[k] for k in ('doc','page','kind','row','col','unit','answer','image')}
        for a,x in outputs.items():
            values=record(r,{k:x[k][i] for k in ('first',)+PASSES})
            t.update({a+'_'+k:v for k,v in values.items()})
        rows.append(t)
    csv_out(dest/'answers.csv',rows)
    csv_out(dest/'failures.csv',[r for r in rows if not r['v23_first_ok'] or not r['v23_same_ok']])
    real=[r for r in rows if r['kind']!='dense']
    result['public']=summary(real)
    result['complex']=summary([r for r in real if '/' in r['col']])
    result['nonempty']=summary([r for r in real if r['answer']!='空'])
    result['blank']=summary([r for r in real if r['answer']=='空'])
    for k in ('dense','image_pdf','digital'):
        result[k]=summary([r for r in rows if r['kind']==k])
    result['by_document']={d:summary([r for r in real if r['doc']==d]) for d in sorted({r['doc'] for r in real})}
    result['gates']=gates(result)
    save(dest/'metrics.json',result)
    print(result['public'],result['regression'],result['gates'])
if __name__=='__main__':score(sys.argv[1])
