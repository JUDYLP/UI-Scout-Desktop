"""Write a Chinese study report from verified, versioned journals."""
from .report import *
from .diagnostics import diagnose
from html import escape
def read(p):return json.loads(p.read_bytes())
def tb(cols,rows):
    def line(tag,vals):return '<tr>'+''.join('<'+tag+'>'+escape(str(v))+'</'+tag+'>' for v in vals)+'</tr>'
    return '<table>'+line('th',cols)+''.join(line('td',v) for v in rows)+'</table>'
def note(text):return '<div class="note">'+text+'</div>'
def sub(text):return '<h2>'+text+'</h2>'
def small(text):return '<p class="small">'+text+'</p>'
def para(text):return '<p>'+text+'</p>'
def d(x):return f"{100*x:+.1f}"
def pval(x):return '<0.001' if x<.001 else f'{x:.3f}'
def ci(x):return f"{100*x['lo']:.1f} 至 {100*x['hi']:.1f}"
def diff(x):return f"{d(x['delta'])} 个百分点，95% 区间 {ci(x)}，p = {pval(x['p'])}"
def draw(title,x,color):
    return f'<div class="bar"><span>{title}</span><div class="track"><div class="fill" style="background:{color};width:{100*x["accuracy"]:.3f}%"></div></div><b>{pct(x["accuracy"])}</b></div>'
def publish(full):
    names=['pro01','v2','venus']+(['full'] if full else [])
    for name in names:assert read(R/name/'audit.json')['status']=='complete'
    diagnose()
    v=read(R/'verification.json')
    assert all(n in v for n in names)
    num=sum(v[n]['raw'] for n in names)-(156 if full else 0)
    assert num==(10478 if full else 1148)
    meta=read(R/'progress.json')
    meta.update(unique_inferences=num,coverage='全量三模型基线和分层消融' if full else '首轮三套分层子集',
                full_done=full,verification=v)
    if full:meta.update(reused=156,added=9330)
    save(R/'progress.json',meta)
    main='full' if full else 'pro01'
    main_n=3162 if full else 52
    main_info='全量 1,581 条标注，每条指令保留两种语言' if full else '26 个软件来源文件各取一条标注，每条指令保留两种语言'
    allrows={n:read(R/n/'results.json') for n in names}
    common=groups([x for x in allrows[main] if x['arm']=='A'],'model')
    models=['base','v3','owl']
    pretty={'v3':'UI-Scout v3','base':'Qwen3-VL-2B','owl':'GUI-Owl 2B','v23':'UI-Scout v23'}
    def pair(n,l,r):return next(x for x in read(R/n/'paired.json') if x['left']==l and x['right']==r)
    u=pair(main,'owl/A','v3/A')
    lng={m:pair(main,m+'/A/cn',m+'/A/en') for m in models}
    primary={m:summary(common[m,]) for m in models}
    test={(x['model'],x['arm']):x for x in read(R/'pro01/metrics.json')}
    a,b=[test[m,'native'] for m in ('v3','owl')]
    def name(m):return pretty[m]
    def rates(m,lang):return summary([r for r in common[m,] if r['lang']==lang])
    def count(x):return f"{x['hits']}/{x['n']}"
    def unit(x):return f"{x['hits']}/{x['n']}（{pct(x['accuracy'])}）"
    def contrast(q):return f"{d(q['delta'])}，区间 {ci(q)}"
    def add(t,s,c):pages.append((t,s,c))
    pages=[]
    head=['模型','中文','英文','合计','命中率','无效输出']
    overview=[[name(m),count(rates(m,'cn')),count(rates(m,'en')),count(primary[m]),pct(primary[m]['accuracy']),primary[m]['status'].get('invalid',0)] for m in models]
    direction='区间跨过零，当前无法判定总体排名。' if u['lo']<=0<=u['hi'] else '区间未跨零。结论限于固定的 960 输入和单点输出要求。'
    prim=f"统一 960 下，GUI-Owl 相对 v3 的命中率差为 {diff(u)}。{direction}"
    more=''
    if full:
        extra=next(z for z in read(R/'full/contrasts.json') if z['subset']=='new' and z['lang']=='both' and z['left']=='owl' and z['right']=='v3')
        more=f"仅看后续每模型追加的 3,110 题，差值为 {diff(extra)}。"
    langtext='；'.join(name(m)+' '+diff(lng[m]) for m in models).replace('；','。')+'。'
    cards='<div class="key">'+''.join(f'<div><b>{k}</b>{t}</div>' for k,t in [(f'{main_n:,}','每模型主比较题量'),('26','软件聚类数'),(f'{num:,}','去重后的推理记录')])+'</div>'
    add('GUI 定位与视觉复核','ScreenSpot-Pro · '+main_info+'。',cards+
        sub('统一视觉预算下的定位准确率')+tb(head,overview)+
        note(prim)+para(f"同题配对中，GUI-Owl 独自命中 {u['wins']} 题，v3 独自命中 {u['losses']} 题。"+more)+
        sub('证据覆盖范围')+para('三模型采用相同的 960 长边上限、图像预处理、外层指令和评分规则。另对 26 张截图的 52 个任务开展原配置、视觉分辨率、多尺度和纠错实验。两个次级评测集仅报告冻结子集。')+
        para('全程使用本地 12 GB 显卡。只保存工具调用文本，没有点击真实界面，没有执行新一轮微调。定位命中率不能代表端到端办公任务完成率。')+
        small('正式结论以各页所列样本范围为准。完整数据、软件版本、权重哈希、评分代码和逐项成本保存在项目目录。'))
    pilot=[[name(m),count(test[m,'A']),pct(test[m,'A']['accuracy']),round(test[m,'A']['ms']),test[m,'A']['status'].get('invalid',0)] for m in ['base','v3','owl','v23']]
    add('中文、英文与原始配置','同图两种语言按题目配对。差值均以百分点表示。',sub('中文减英文')+
        tb(['模型','中文','英文','差值','95% 区间','p'],[[name(m),pct(rates(m,'cn')['accuracy']),pct(rates(m,'en')['accuracy']),d(lng[m]['delta']),ci(lng[m]),pval(lng[m]['p'])] for m in models])+
        small('以软件为单位整簇重采样，同图双语不拆开。未发现显著差异时仍不能证明语言等效。')+
        sub('首轮分层对照 · 固定 52 个任务')+tb(['模型','统一输入命中','准确率','均值 ms','无效输出'],pilot)+
        para('v23 比底座多命中两题，比 v3 少两题。样本规模和底座格式失败均会影响比较，不能断言专项训练引发遗忘。')+
        sub('各自原始配置 · 同一组 52 题')+
        tb(['配置','命中','拒答','均值 Token','均值 ms','峰值 MiB'],[[label,count(x),pct(x['refusal']),round(x['tokens']),round(x['ms']),round(x['peak'])] for label,x in [('v3 原推理规则',a),('GUI-Owl 官方适配',b)]])+
        para(f"v3 有 {a['status'].get('abstain',0)} 次明确拒答。GUI-Owl 按原图闭区间命中 {count(b)}，按官方向外取整诊断为 {pct(b['rounded'])}。配置同时改变模板、像素预算和解码限制。")+
        small('GUI-Owl 沿用官方系统提示和坐标规则，采用单卡、PIL 与固定贪心解码。该结果不等同于官方分布式复现。'))
    visible=read(R/'pro01/visibility.json')
    misses={m:sum(x['n'] for x in visible if x['axis']=='initial_crop' and x['model']==m and x['arm']=='C' and x['band']=='outside') for m in ('v3','owl')}
    resolution=''.join(draw(('v3' if m=='v3' else 'Owl')+' · '+s,test[m,k],color) for m,color in [('v3','#127c76'),('owl','#4462a1')] for k,s in [('A','960'),('mid','1400'),('B','1920')])
    add('增加像素和局部放大的效果','以下每行使用同一组 52 个任务。条形长度以 100% 为满格。',resolution+
        sub('单次全图与多次定位')+tb(['策略','v3 命中','Owl 命中','v3 均值 ms','Owl 均值 ms'],[[LABEL[k],count(test['v3',k]),count(test['owl',k]),round(test['v3',k]['ms']),round(test['owl',k]['ms'])] for k in ['A','mid','B','C','D','E','F']])+
        note(f"GUI-Owl 在 1920 相对 960 的增量为 {diff(pair('pro01','owl/B','owl/A'))}。探索性比较未做多重检验校正。")+
        para(f"v3 有 {misses['v3']} 题、GUI-Owl 有 {misses['owl']} 题的局部区域完全不含目标。即使双图可见全局，输出仍限制在末图。裁剪位置由模型初答唯一确定。")+
        small('两模型的首答均未达到 0.30 自动接受阈值，F 实际上每题都走 C，未节约调用次数。'))
    labels={'B':'高清独立','C':'局部独立','same':'同图加初答','high':'高清加初答','E':'局部加初答'}
    choices=[(m,k,test[m,k]) for m in ['v3','owl'] for k in labels]
    add('初答是否干扰复核','修复率以初始错误为分母，改坏率以初始正确为分母。覆盖率使用固定置信度阈值。',tb(['模型','策略','命中','修复','改坏','净增题数','接受覆盖'],[[m,labels[k],count(x),pct(x['repair']),pct(x['damage']),x['fixed']-x['broken'],pct(x['coverage'])] for m,k,x in choices])+
        sub('保持视图不变，只增加初答和复核提示')+
        tb(['提供初答后的差值','v3 / 点','Owl / 点','Owl 95% 区间','Owl p'],[[title,d(pair('pro01','v3/'+k,'v3/'+j)['delta']),d(pair('pro01','owl/'+k,'owl/'+j)['delta']),ci(pair('pro01','owl/'+k,'owl/'+j)),pval(pair('pro01','owl/'+k,'owl/'+j)['p'])] for title,k,j in [('同图','same','A'),('高清','high','B'),('局部','E','C')]])+
        note('GUI-Owl 的高清独立预测命中 16 题，提供初答后为 12 题。局部从 15 题降至 12 题。v3 三组净差均为零。现有证据尚不足以确认初答锚定效应。')+
        para('所有复核都由程序触发。C 不提供初答文字，但裁剪位置本身携带首次预测信息。不能据此证明模型会自主发起纠错，也没有真实环境反馈。'))
    add('12 GB 显卡上的推理成本','RTX 5070 Ti Laptop · BF16 · batch 1 · 预热后逐题测量。',tb(['模型','配置','调用','Token','均值 ms','P95 ms','题/秒','MiB'],[[m,LABEL[k],round(x['calls'],1),round(x['tokens']),round(x['ms']),round(x['p95']),round(x['qps'],2),round(x['peak'])] for m in ['v3','owl'] for k in ['A','mid','B','C','D','E','high'] for x in [test[m,k]]])+
        sub('如何选配置')+para('统一模板组内，v3 的 1400 与 GUI-Owl 的 1920 分别命中 14 和 16 题，平均耗时均约 0.93 秒。局部独立复核未超过各自表现最好的单次方案。原始配置单列在第 2 页。')+
        small('多次推理累加首答及复核的时延和视觉 Token，峰值取较大者。测量含缩放、编码、解码和解析，排除读盘、冷启动和排队。峰值是 PyTorch 分配量，不能直接换算为视觉层训练所需显存。'))
    other=tb(['集合','任务','底座','v3','Owl'],[[label,len(allrows[n])//3,*[count(summary([r for r in allrows[n] if r['model']==m])) for m in models]] for n,label in [('v2','ScreenSpot-v2'),('venus','VenusBench-GD 元素定位')]])
    add('外部检查与错误复盘','两个次级集合独立抽样和计分。未将它们与 ScreenSpot-Pro 合并。',other+
        small('各自从桌面、移动和网页三个类别分别抽 4 条。ScreenSpot-v2 英文，VenusBench-GD 中英配对。仅作迁移检查，不作排行榜比较。')+
        sub('三类有原图证据的案例')+
        para('PyCharm 的中文题要求添加运行配置。v3 首答位于标注的 Add new…，局部复核转到同屏 Add new run configuration… 链接。原协议计改坏。另一入口功能是否等价尚未验证。')+
        para('Linux 清空垃圾箱题中，目标框纵向范围是 785 至 812。中文初答的纵坐标为 777.6，局部复核后为 799.6。可以确认纵向偏差被修正，无法据此确定内部原因。')+
        para('Android Studio 截图题中，底座返回四个整数，违反单点输出要求。另一次 v3 局部复核将点从模拟器画面移到相机图标。两个模型的错误应分别解释。')+
        sub('研究边界与下一轮')+
        para('保留两条底座候选。先按真实办公工作负载对比中文指令、拒答与小目标，独立检查格式遵循和视觉证据。暂不投入付费扩容。')+
        para('候选课题为有效像素和命中率、初答锚定与位置泄漏、置信度校准和选择性错误。用新开发样本匹配提示长度、固定裁剪中心并控制计算量。')+
        small('软件整簇自助法 10,000 次，双侧符号翻转 20,000 次，种子 2401。公开权重存在未知训练重叠风险。证据见 V24_PROTOCOL.md、各集合的锁文件和原始 JSONL。'))
    css=Path('v24/paper.css').read_text(encoding='utf8')
    doc='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>UI-Scout v24 · 视觉定位实验</title><style>'+css+'</style>'
    for i,(t,s,body) in enumerate(pages,1):
        doc+=f'<section><header><strong>UI-SCOUT　/　24</strong><span>GUI 定位研究　·　{"全量基线" if full else "分层子集"}　/　{num:,} 次推理</span></header><main><h1>{t}</h1><p class="lead">{s}</p>{body}</main><footer><span>离线截图实验　·　不执行鼠标操作　·　无新训练</span><b>0{i}　/　0{len(pages)}</b></footer></section>'
    write('v24-evaluation.html',doc+'</html>')
    if full:
        template=Path('v24/review.html').read_text(encoding='utf8')
        write('review.html',template.replace('__DATA__',json.dumps(allrows,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')))
        heading='# 同预算定位与原始配置'
        first=(R/'MODEL_COMPARISON.md').read_text(encoding='utf8').split(heading)[-1]
        write('MODEL_COMPARISON.md','# ScreenSpot-Pro 全量基线\n\n'+md(head,overview)+'\n\n'+prim+more+'\n\n中文减英文分别为 '+langtext+'\n\n'+heading+first)
    failure=[]
    for model in models:
        current=common[model,]
        valid=[x for x in current if x['status']=='ok']
        invalid=[x for x in current if x['status']=='invalid']
        quads=sum(bool(re.fullmatch(r'\s*\[\s*\d+(?:\s*,\s*\d+){3}\s*\]\s*',x['raw'])) for x in invalid)
        failure.append(dict(model=model,n=len(current),hits=primary[model]['hits'],valid_miss=sum(not x['correct'] for x in valid),invalid=len(invalid),four_int_list=quads,other=len(current)-len(valid)-len(invalid),valid_accuracy=avg(x['correct'] for x in valid)))
    table(R/main/'formats.csv',failure)
    save(R/main/'formats.json',failure)
    findings=md(['模型','任务','命中','有效点未中','格式无效','其中四整数列表','拒答或其他','有效点内命中率'],[[name(x['model']),x['n'],x['hits'],x['valid_miss'],x['invalid'],x['four_int_list'],x['other'],pct(x['valid_accuracy'])] for x in failure])
    intro='# 统一 960 配置的错误分解'
    target=R/'ERROR_ANALYSIS.md'
    write(target.name,target.read_text(encoding='utf8').split(intro)[0].rstrip()+'\n\n'+intro+'\n\n'+findings+'\n\n四整数列表是格式无效的子集，未重新解码或重新评分。各模型有效输出的题目集合不同，有效点内命中率仅用于诊断。\n\n人工对照原图确认，PyCharm 中文例的复核点位于另一处 Add new run configuration… 链接。无法确认功能等价，保持原标注与计分。Linux 清空垃圾箱例的首答在控件上方，不能仅凭几何距离断言错误原因。')
    write('RESEARCH_FINDINGS.md',f'''# v24 实验结论

{main_info}。主比较使用 {main_n} 个配对任务。消融固定为首轮 52 个任务。原始配置、次级子集与统一预算不能混排。

1. {prim}{more}
2. 中文减英文的差异按软件整簇估计。{langtext}
3. 在 52 题上，v3 的 960、1400、1920 分别命中 9、14、13 题。GUI-Owl 分别命中 5、9、16 题。视觉分辨率会影响结果。底座单点格式错误、v3 原配置拒答也重要。未操纵训练数据，无法将差异归因于数据质量。
4. 局部独立预测 v3 命中 12 题，GUI-Owl 命中 15 题。各自均低于最好的单次全图配置。裁剪把目标完全排除在外的题数分别为 20 和 13。两模型的 F 都退化为每题调用 C，没有降低成本。
5. 同图提供初答无净增益。GUI-Owl 在高清视图少命中 4 题，在局部少命中 3 题。两项配对区间均包含零。v3 对应净差为零。复核均由程序触发，尚未验证自发纠错。
6. 统一模板组内，GUI-Owl 1920 命中 16/52，平均约 933 ms。v3 1400 命中 14/52，约 923 ms。各自原配置 v3 为 {unit(a)}，GUI-Owl 为 {unit(b)}，平均耗时分别为 {a['ms']:.0f} 和 {b['ms']:.0f} ms。成本取舍见 HARDWARE_PROFILE.md。
7. 当前仍保留 Qwen3-VL 和 GUI-Owl，暂不改桌面默认模型。下一步先以中文办公、可接受时延和拒答率为独立决策依据。v23 的同题观察不足以验证通用能力遗忘。
8. 暂不购买更大显存。单卡推理可行不能证明视觉层训练的投资回报。先比较相同数据和固定像素预算下的语言层或投影层小规模适配。
9. 可继续研究控件有效像素与命中率、裁剪位置泄漏与初答暗示、置信度校准及选择性风险。以上是研究假设，未声称新颖性。

所有比较均按冻结规则保留失败。首轮探索结论与扩展基线属于同一公开数据集。无法排除预训练污染、同屏替代入口和少量标注歧义。复核未使用真实环境反馈。''')
if __name__=='__main__':
    import sys
    publish('--full' in sys.argv)
