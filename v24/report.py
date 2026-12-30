"""Generate offline review and research tables from sealed predictions. No torch required."""
from .stats import *
LABEL={'A':'全图 960','mid':'全图 1400','B':'全图 1920','C':'局部独立','D':'全图与局部','E':'局部含初答','F':'条件放大','same':'同图含初答','high':'高清含初答','native':'原配置适配'}
def pct(x):return '—' if x is None else f'{100*x:.1f}%'
def md(cols,rows):
    return '\n'.join(['| '+' | '.join(map(str,x))+' |' for x in [cols,['---']*len(cols),*rows]])
def write(file,body):
    (R/file).write_text(body.strip()+'\n',encoding='utf8')
def render(interim):
    names=['pro01']+[n for n in ['v2','venus'] if not interim or len(list((D/n).glob('raw-*.jsonl')))==3]
    datasets={n:list(scored(n)) for n in names}
    ins={}
    for n,v in datasets.items():ins[n]=analyze(n,v,not interim)
    rows=datasets['pro01']
    metrics,contrasts=ins['pro01']
    raw_count=sum(len([x for x in v if x['arm']!='F']) for v in datasets.values())
    phase='阶段报告 · 尚未跑完' if interim else '分层子集报告'
    top=f'{phase}。共保存 {raw_count} 条实际推理记录。F 为离线重放，不重复计数。'
    baseline=[x for x in rows if x['arm']=='A']
    matched=[]
    pair=[]
    for model in ['v3','owl']:
        d={a:v for (a,),v in groups([x for x in rows if x['model']==model],'arm').items()}
        required=list(LABEL)[:-1]
        if not all(a in d for a in required):continue
        keys=set.intersection(*[{x['id'] for x in d[k]} for k in required])
        valid={k:[x for x in d[k] if x['id'] in keys] for k in required}
        if not keys:continue
        for a,v in valid.items():matched.append(dict(model=model,arm=a,**summary(v)))
        for x,y in [('B','A'),('mid','A'),('same','A'),('high','B'),('E','C'),('D','C'),('C','A'),('E','A'),('F','A')]:
            pair.append(dict(model=model,left=x,right=y,**paired(valid[x],valid[y])))
    for k,v in [('matched',matched),('matched-pairs',pair)]:
        save(R/'pro01'/(k+'.json'),v)
        table(R/'pro01'/(k+'.csv'),v)
    html=Path('v24/review.html').read_text(encoding='utf8')
    write('review.html',html.replace('__DATA__',json.dumps(datasets,ensure_ascii=False).replace('<',r'\u003c')))
    def report(name,title,body):
        write(name+'.md',f'# {title}\n\n{top}\n\n{body}\n')
    comp=md(['评测集','模型','配置','命中','准确率','无效','非标准取整诊断'],[
        [n,x['model'],LABEL[x['arm']],f"{x['hits']}/{x['n']}",pct(x['accuracy']),x['status'].get('invalid',0),pct(x['rounded'])] for n in names for x in ins[n][0] if x['arm'] in ['A','native']])
    tests=md(['左','右','净差 / 百分点','95% 区间','p','左独赢','右独赢'],[
        [x['left'],x['right'],round(x['delta']*100,2),f"{100*x['lo']:.1f} 至 {100*x['hi']:.1f}",round(x['p'],4),x['wins'],x['losses']] for x in contrasts if x['left'].endswith(('/A','/A/cn','/native'))])
    report('MODEL_COMPARISON','同预算定位与原始配置',f'''ScreenSpot-Pro 首轮每个来源文件一张图，每图中英文各一题。原配置与同预算成绩分列。表中没有出现的配置尚未完成。各评测集独立计分。

{comp}

## 主集配对结果

{tests}

统一 960 下 v3 与 GUI-Owl 相差 4 次命中。差值区间包含零，不能判定总体优劣，也无法证明等效。v23 相对底座多 2 次命中，低于 v3 两次，不能由此断言遗忘。底座无效输出多，原始单点评分对输出格式敏感。''')
    intro='只比较同一模型所有非原始配置均完成的题目，实际进度按行显示。未配齐的记录仍完整保存在 results.json。中途截面按软件名排序，不能外推全体。'
    def perf(vals):
        return md(['模型','配置','命中','准确率','平均调用','视觉 Token','均值 ms','P95 ms','题/秒','峰值 MiB'],[
            [x['model'],LABEL[x['arm']],f"{x['hits']}/{x['n']}",pct(x['accuracy']),round(x['calls'],2),round(x['tokens'] or 0),round(x['ms'] or 0),round(x['p95'] or 0),round(x['qps'] or 0,2),round(x['peak'])] for x in vals])
    def diffs(keys):
        return md(['模型','比较','簇数','差值 / 百分点','95% 区间','p'],[
            [x['model'],x['left']+' − '+x['right'],x['clusters'],round(x['delta']*100,2),f"{x['lo']*100:.1f} 至 {x['hi']*100:.1f}",round(x['p'],4)] for x in pair if (x['left'],x['right']) in keys])
    report('RESOLUTION_ABLATION','实际视觉分辨率与定位',intro+'\n\n'+perf([x for x in matched if x['arm'] in ['A','mid','B']])+'\n\n'+diffs([('mid','A'),('B','A')])+'''

名义 1400 可舍入为 1408。逐题 views 保存输入前后尺寸、各轴缩放、视图范围和视觉 Token，effective 为可见目标与视图交集映射后的宽高。没有用开发图 2560 或原图的耗时推断测试准确率。''')
    report('VISUAL_REFINEMENT','原图局部复核与计算成本',intro+'\n\n'+perf([x for x in matched if x['arm'] in 'ABCDEF'])+'\n\n'+diffs([('D','C'),('C','A'),('E','A'),('F','A')])+'''

C、D、E 依据初答定位半宽半高裁剪区。C 未收到初答文字，但裁剪范围本身透露了初答位置。双图 D 要求输出相对末图坐标。F 以 0.30 为阈值，平均调用接近 2 时没有节约算力的证据。''')
    changes=md(['模型','配置','初答','最终','修复','改坏','原错不动','错改错','净增 / 点','拒答','覆盖','接受后错误'],[
        [x['model'],LABEL[x['arm']],pct(x['initial']),pct(x['accuracy']),pct(x['repair']),pct(x['damage']),pct(x['kept_wrong']),pct(x['wrong_to_wrong']),round(x['net']*100,2),pct(x['refusal']),pct(x['coverage']),pct(x['selective_error'])] for x in matched])
    report('SELF_CORRECTION','初答提示与视觉证据',intro+'\n\n'+changes+'\n\n'+diffs([('same','A'),('high','B'),('E','C')])+'''

同图复核、高清复核、局部复核均由程序显式触发。B 是高清独立预测，C 至 F 使用工具。初答提示还带有复核措辞，不能将差异完全归因于锚定效应。没有观察模型自发选择复核，也没有环境反馈。零分母用横线表示。错误保持总比例见 still_wrong，原错不动按像素坐标完全相等判定。''')
    hardware=json.loads((D/'pro01/lock.json').read_bytes())
    dev=list(lines(D/'dev.jsonl'))
    table(R/'dev.csv',dev)
    devtab=md(['模型','名义长边','实际尺寸','Token','ms','峰值 MiB'],[[x['model'],'原图' if x['arm']=='0' else x['arm'],'×'.join(map(str,x['views'][0]['actual'])),x['tokens'],round(x['ms']),round(x['peak'])] for x in dev if x['arm'].isnumeric() and x['views']])
    report('HARDWARE_PROFILE','单卡成本与显存探测',f"""{hardware['gpu']}，总显存 {hardware['vram']//2**20} MiB。BF16，单题、单模型串行。以下按实际完成的题统计，样本量可能不同。

{perf(metrics)}

## 独立开发图探测

{devtab}

峰值为 PyTorch 分配显存，不能直接代表整卡占用。吞吐不含文件解码、冷启动或队列等待。首轮 owl 在权重未下载完成时加载失败，保留 pilot.log，校验后完整探测见 pilotowl.log。""")
    group=md(['维度','值','模型','命中','准确率'],[[field,str(k),m,f"{sum(x['correct'] for x in v)}/{len(v)}",pct(avg(x['correct'] for x in v))] for field in ['lang','ui','category','area_bin','display'] for (k,m),v in sorted(groups(baseline,field,'model').items())])
    examples=[]
    for pred in [lambda x:x['error']=='invalid',lambda x:x['arm']=='E' and not x['initial_ok'] and x['correct'],lambda x:x['arm']=='E' and x['initial_ok'] and not x['correct'],lambda x:x['arm']=='B' and x['error']=='unknown']:
        r=next((x for x in rows if pred(x)),None)
        if r:examples.append(f"- {r['id']} · {r['model']}/{r['arm']}，初答{'命中' if r['initial_ok'] else '未命中'}，最终判分 {r['error']}。")
    report('ERROR_ANALYSIS','错误与未确定成因','\n'.join(examples)+'''

相邻误选、语义误解、坐标精度不足需要额外证据。当前有效但未命中均标为 unknown，不能据距离分配原因。逐软件和逐配置明细见 pro01/groups.json。原始坐标仅在本地结果中提供。

'''+group)
    save(R/'progress.json',dict(phase=phase,actual_inferences=raw_count,results={n:len(v) for n,v in datasets.items()},
        pro={x['model']+'/'+x['arm']:x['n'] for x in metrics},matched={x['model']:x['n'] for x in matched}))
if __name__=='__main__':
    import sys
    render('--interim' in sys.argv)
