"""Offline scoring only. No answer substitution."""
from .core import *
import csv,sys
from decimal import Decimal
def csv_out(dest,rows):
    if not rows:
        dest.write_text('',encoding='utf-8-sig');return
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k:("'"+v if isinstance(v,str) and v.startswith(('=','+','@','-')) and number(v) is None else v) for k,v in r.items()})
def ratio(n,d):return n/d if d else None
def summary(rows):
    stats=dict(n=len(rows))
    for arm in ['base','v21','v22']:
        a=[r[arm+'_ok'] for r in rows]
        b=[r[arm+'_check_ok'] for r in rows]
        stats[arm]=dict(first=sum(a),second=sum(b),fixed=sum(not i and j for i,j in zip(a,b)),spoiled=sum(i and not j for i,j in zip(a,b)))
        if arm!='base' and arm+'_gate' in rows[0]:
            gate=[r[arm+'_gate'] for r in rows]
            final=[y if act else x for x,y,act in zip(a,b,gate)]
            stats[arm].update(triggers=sum(gate),true_alerts=sum(act and not x for act,x in zip(gate,a)),gated=sum(final),gate_fixes=sum(not x and y for x,y in zip(a,final)),gate_spoils=sum(x and not y for x,y in zip(a,final)))
    stats['gain_pp']=round(100*(stats['v22']['first']-stats['v21']['first'])/len(rows),2)
    stats['improved']=sum(not r['v21_ok'] and r['v22_ok'] for r in rows)
    stats['lost']=sum(r['v21_ok'] and not r['v22_ok'] for r in rows)
    return stats
def office(split,run,arm):
    folder=O/run
    traces=read(D/run/(arm+'-office.json'))
    back=read(folder/(arm+'-readback.json'));key=read(D/split/'office_key.json')
    jobs=read(D/split/'jobs.json')
    cards=read(D/split/'pages.json')
    require(len(traces)==len(jobs)==len(back)+1,'job count')
    records=[];flags=[];errors=[];read_ok=0
    for t,b,j in zip(traces[:-1],back,jobs[:-1],strict=True):
        doc=j['doc'];refs=key[doc];card=cards[doc]
        require(t['job']==j and t['arm']==arm and b['hash']==sha(folder/b['file']),'trace mismatch')
        page_ok=b['page']==refs[0]['page']
        unit_ok=b['unit']==refs[0]['unit']
        want=Decimal(refs[0]['answer'])-Decimal(refs[1]['answer'])
        calc_ok=b['delta'] is not None and Decimal(b['delta'])==want and b['formula']=='=IF(COUNT(B4:B5)=2,B4-B5,"待复核")'
        provenance=b['source']==card['url']+'#page='+str(refs[0]['page']) and card['sha'] in b['digest'] and j['version'] in b['header'] and b['rows']==j['rows'] and b['column']==j['col'] and card['file'] in b['file'].replace('.xlsx','.pdf')
        cells=[correct(v,r) for v,r in zip(b['values'],refs,strict=True)]
        conflict=[correct(v['again'],r) for v,r in zip(t['values'],refs,strict=True)]
        read_ok+=sum(cells)
        flags+=b['review']
        bad=[not (v and unit_ok and page_ok and provenance) for v in cells];errors+=bad
        records.append(dict(doc=doc,page=b['page'],page_ok=page_ok,unit=b['unit'],unit_ok=unit_ok,read=cells,focused=conflict,expected=[r['answer'] for r in refs],actual=b['values'],formula_ok=calc_ok,source_ok=provenance,review=b['review'],passed=not any(bad) and calc_ok and not any(b['review']),seconds=t['seconds']))
    missed=sum(e and not f for e,f in zip(errors,flags))
    return dict(tasks=len(records),passed=sum(r['passed'] for r in records),page_ok=sum(r['page_ok'] for r in records),missing_rejected=traces[-1]['page'] is None,cells=len(flags),numeric_ok=read_ok,focused_ok=sum(sum(r['focused']) for r in records),errors=sum(errors),review=sum(flags),accepted=len(flags)-sum(flags),escaped=missed,review_rate=ratio(sum(flags),len(flags)),error_among_accepted=ratio(missed,len(flags)-sum(flags)),error_recall=ratio(sum(errors)-missed,sum(errors)),details=records)
def score(split,run):
    folder=O/run;raw=D/run
    seal=read(raw/'seal.json')
    for name,h in seal.items():require(sha(raw/name)==h,'prediction drift')
    if split=='blind':
        from .lock import verify
        verify()
        for name,h in read(D/'test_lock.json')['files'].items():require(sha(ROOT/name)==h,'reference drift')
    gold=read(D/split/'gold.json')+read(D/split/'extra.json')
    inputs=read(D/split/'input.json')+read(D/split/'extra_input.json')
    require(inputs==[dict(q=r['q'],image=r['image']) for r in gold],'misalignment')
    arms={a:read(raw/(a+'.json')) for a in ['base','v21','v22']}
    margins={a:read(raw/(a+'-decisions.json')) for a in ('v21','v22')}
    for a in arms.values():require(len(gold)==len(a['first'])==len(a['second']),'incomplete')
    records=[]
    for i,r in enumerate(gold):
        require(number(r['answer']) is not None,'invalid reference')
        t={k:r[k] for k in ['doc','page','image','kind','row','col','unit','answer']}
        t['complex']='/' in r['col'];t['merged']=r['merged']
        for arm,a in arms.items():
            t[arm]=a['first'][i];t[arm+'_ok']=correct(t[arm],r)
            t[arm+'_check']=a['second'][i];t[arm+'_check_ok']=correct(t[arm+'_check'],r)
            if arm!='base':
                t[arm+'_margin']=margins[arm][i]
                t[arm+'_gate']=margins[arm][i]>0
                t[arm+'_final']=t[arm+'_check'] if t[arm+'_gate'] else t[arm]
        records.append(t)
    csv_out(folder/'answers.csv',records)
    csv_out(folder/'failures.csv',[r for r in records if not r['v22_ok'] or not r['v22_check_ok']])
    result={}
    for tag,cond in [('public',lambda r:r['kind'] in ('digital','image_pdf')),('public_complex',lambda r:r['complex'] and r['kind'] in ('digital','image_pdf')),('merged',lambda r:r['merged']),('sim',lambda r:r['kind']=='sim'),('dense',lambda r:r['kind']=='dense'),('image_pdf',lambda r:r['kind']=='image_pdf'),('digital',lambda r:r['kind']=='digital')]:
        part=[r for r in records if cond(r)]
        if part:result[tag]=summary(part)
    save(folder/'by-document.json',{d:summary([r for r in records if r['doc']==d]) for d in sorted({r['doc'] for r in records})})
    save(folder/'metrics.json',result)
    for a in ['v21','v22']:
        report=office(split,run,a);save(folder/(a+'-office.json'),report)
        print(a,{k:v for k,v in report.items() if k!='details'})
    if split=='blind':
        if (raw/'shadow.json').exists():
            shadow=read(raw/'shadow.json')
            stats={}
            for k in ['public','sim','dense']:
                sub=[(r,m>0) for r,m in zip(records,shadow,strict=True) if (r['kind'] in ['image_pdf','digital'] if k=='public' else r['kind']==k)]
                stats[k]=dict(n=len(sub),errors=sum(not r['v22_ok'] for r,_ in sub),alarms=sum(a for r,a in sub),true_alarms=sum(a and not r['v22_ok'] for r,a in sub),hypothetical=sum(r['v22_check_ok'] if a else r['v22_ok'] for r,a in sub))
            save(folder/'rejected-critic.json',stats)
        old=read(ROOT/'training/v21/blind/tasks.json')
        pred=read(raw/'regression.json')
        baseline=read(ROOT/'training/v21/predictions/tuned.json')['pred']
        cases=[dict(id=r['id'],row=r['row'],col=r['col'],answer=r['answer'],v21=a,v22=b,v21_ok=correct(a,r),v22_ok=correct(b,r)) for r,a,b in zip(old,baseline,pred,strict=True)]
        csv_out(folder/'regression.csv',cases)
        print('old',sum(r['v22_ok'] for r in cases))
    print(result)
if __name__=='__main__':score(*sys.argv[1:])
