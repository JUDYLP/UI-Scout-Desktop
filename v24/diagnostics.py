"""Descriptive diagnostics, never consulted by the inference or scoring process."""
from .stats import *
from .report import md,pct
def diagnose():
    rows=json.loads((R/'pro01/results.json').read_bytes())
    by=groups(rows,'model','arm')
    analysis=[]
    for m in ('v3','owl'):
        crop={x['id']:x for x in by[m,'C']}
        if len(crop)!=52 or any(len(by[m,k])!=52 for k in ('A','B','D','E')):
            raise ValueError('Wait for all 52 A-E predictions per model before running crop diagnostics')
        for a in ('A','mid','B','C','D','E','F','same','high','native'):
            for x in by[m,a]:
                c=crop[x['id']]
                l,t,r,b=c['bbox']
                gt_center=[(l+r)/2,(t+b)/2]
                eff=c['effective']
                can=bool(eff and min(eff)>0)
                covers=bool(c['crop'] and hit(gt_center,c['crop']))
                aspect=min(x['effective']) if x['effective'] else None
                analysis.append(dict(id=x['id'],model=m,arm=a,correct=x['correct'],initial_ok=x['initial_ok'],
                    initial_crop=('center' if covers else 'partial' if can else 'outside'),
                    initial_conf_group='missing' if x['confidence'] is None else 'low' if x['confidence']<.30 else 'high',
                    target_short=aspect,visibility='missing' if aspect is None else '0' if aspect==0 else '<8' if aspect<8 else '8 to <16' if aspect<16 else '>=16'))
    sub=[]
    for axis in ['initial_crop','visibility','initial_conf_group']:
        for (m,a,band),v in groups(analysis,'model','arm',axis).items():
            if axis=='initial_conf_group' and a!='A':continue
            sub.append(dict(model=m,arm=a,axis=axis,band=band,n=len(v),hits=sum(r['correct'] for r in v),
                    fixes=sum(not r['initial_ok'] and r['correct'] for r in v),accuracy=avg(r['correct'] for r in v)))
    for k,v in [('visibility',sub),('visibility-items',analysis)]:
        table(R/'pro01'/(k+'.csv'),v)
        save(R/'pro01'/(k+'.json'),v)
    content=md(['模型','裁剪与目标','题量','A','B','C','D','E'],[[m,label,len(v),*[sum(x['correct'] for x in by[m,a] if x['id'] in v) for a in 'ABCDE']] for m in ['v3','owl'] for key,label in [('center','含中心'),('partial','部分相交但不含中心'),('outside','完全无交集')] for v in [{x['id'] for x in analysis if x['model']==m and x['arm']=='C' and x['initial_crop']==key}]])
    write=R/'CROP_DIAGNOSTICS.md'
    write.write_text('# 裁剪可见性诊断\n\n仅用于评分后诊断。以下每行按 C 的预测裁剪区分组，数字为各策略在相同题上的命中数。全图 A、B 与双图 D 仍可使用整图。无交集时，C 和 E 的合法输出无法进入目标框。\n\n'+content+'\n\n分组受初次定位质量影响，不能将条件差异解释为因果效应。pro01/visibility.csv 另按末图控件可见短边和 A 的原始置信度分组。没有用真值生成裁剪区或改变任何预测。\n',encoding='utf8')
if __name__=='__main__':diagnose()
