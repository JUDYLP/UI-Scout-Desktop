"""Descriptive follow-up only, never used to tune or rescore a model."""
from v22.core import *
from collections import Counter
import csv,sys
def percent(v):
    return '无分母' if v is None else f'{100*v:.1f}%'
def report(split,run):
    path=O/run
    rows=list(csv.DictReader((path/'answers.csv').open(encoding='utf-8-sig')))
    scores=read(path/'metrics.json')
    docs=read(path/'by-document.json')
    jobs=read(D/split/'jobs.json')[:-1]
    cards=read(D/split/'pages.json')
    group={r['doc']:r['title'] for r in jobs}
    def first(q,a):return str(q[a]['first'])+'/'+str(q['n'])
    md=['# UI-Scout v22 ｜ '+('盲测首测' if split=='blind' else '开发集')+'复盘','',
        '表内的净变化以 v21 为基准。模型首答只使用指定页和问题，复读只多看自己的首答。整份文件任务独立计分。','',
        '| 分组 | 底座首答 | v21 首答 | v22 首答 | 净变化（百分点） | 复读改对 | 复读改坏 | 判错触发 | 触发后正确数 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k,title in [('public','公开文件'),('image_pdf','其中图片型'),('digital','其中电子页'),('public_complex','其中多级列头'),('sim','模拟常规'),('dense','模拟密集')]:
        if k not in scores:continue
        q=scores[k];a=q['v22']
        md.append(f"| {title} | {first(q,'base')} | {first(q,'v21')} | {first(q,'v22')} | {q['gain_pp']:+.2f} | {a['fixed']} | {a['spoiled']} | {a['triggers']} | {a['gated']} |")
    md.extend(['','## 公开来源逐份对照','','下表链接指向公开原件。缺页、续页和实际试题请在本地查看页核对。','',
               '| 来源 | 目标表 | 题图物理页 | v21 | v22 | 改对 | 新错 |','|---|---|---|---:|---:|---:|---:|'])
    gains=[]
    for k,title in group.items():
        q=docs[k];pages='、'.join(str(x) for x in sorted(set(int(r['page']) for r in rows if r['doc']==k)))
        md.append(f"| [{k}]({cards[k]['url']}) | {title} | {pages} | {first(q,'v21')} | {first(q,'v22')} | {q['improved']} | {q['lost']} |")
        gains.append(q['gain_pp'])
    md+=['',f"逐文件等权平均净变化为 {sum(gains)/len(gains):+.2f} 个百分点。{sum(x>0 for x in gains)} 份上升，{sum(x<0 for x in gains)} 份下降，{sum(x==0 for x in gains)} 份持平。文件内各题相关，不能把格数当作独立文档数。"]
    md+=['','## 错行和错列的线索','','以下仅对照同页已提问的格子。碰到同值不代表已证明模型看错位置，未命中也不代表一定是字符识别错误。','',
         '| v22 错误类型 | 公开文件 | 常规模拟 | 密集模拟 |','|---|---:|---:|---:|']
    counts={k:Counter() for k in ['public','sim','dense']}
    for r in rows:
        if r['v22_ok']=='True':continue
        peers=[s for s in rows if s['image']==r['image'] and number(s['answer'])==number(r['v22'])]
        row=any(s['row']==r['row'] for s in peers)
        col=any(s['col']==r['col'] for s in peers)
        kind='public' if r['doc'] in cards else r['kind']
        err='无效输出' if number(r['v22']) is None else '答空或漏空' if '空' in (number(r['v22']),r['answer']) else '行列均有同值' if row and col else '同列其他行' if col else '同行其他列' if row else '其他或无从判断'
        counts[kind][err]+=1
    for err in ['同列其他行','同行其他列','行列均有同值','答空或漏空','无效输出','其他或无从判断']:
        md.append('| '+err+' | '+' | '.join(str(v[err]) for v in counts.values())+' |')
    md+=['','## 完整文件任务','','每份三格。版次随任务给出，程序负责渲染、换图、写入和回读，模型匹配表格并读取数值和单位。','',
        '| 版本 | 完成 | 找页正确 | 全页数字正确 | 换图数字正确 | 待查 | 错误自动接受 | 错误检出率 | 缺表停止 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name in ['v21','v22']:
        o=read(path/(name+'-office.json'))
        md.append(f"| {name} | {o['passed']}/{o['tasks']} | {o['page_ok']} | {o['numeric_ok']}/{o['cells']} | {o['focused_ok']}/{o['cells']} | {o['review']}/{o['cells']} | {o['escaped']}/{o['accepted']} | {percent(o['error_recall'])} | {'是' if o['missing_rejected'] else '否'} |")
    md+=['','### v22 未通过项','']
    keys=read(D/split/'office_key.json')
    for d in o['details']:
        if d['passed']:continue
        k=d['doc'];issues=[]
        if not d['page_ok']:issues.append(f"定位为 {d['page'] or '未找到'}，参考页 {keys[k][0]['page']}")
        if not d['unit_ok']:issues.append(f"单位为 {d['unit']}，参考单位 {keys[k][0]['unit']}")
        for idx,ref in enumerate(keys[k]):
            if not d['read'][idx]:issues.append(f"{ref['row']} 读作 {d['actual'][idx] if d['actual'][idx] is not None else '无数值'}，参考值 {ref['answer']}")
        if any(d['review']):issues.append(str(sum(d['review']))+' 格待复核')
        if not d['formula_ok']:issues.append('差额不可用或与参考差额不符')
        md.append('- '+k+'　'+'。'.join(issues)+'。')
    if o['passed']==o['tasks']:md.append('无。')
    md+=['','[逐题看图](review.html) · [全部读数](answers.csv) · [错误明细](failures.csv) · [工作簿验收](v22-office.json)']
    (path/'results.md').write_text('\n'.join(md)+'\n','utf8')
if __name__=='__main__':report(*sys.argv[1:])
