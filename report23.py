"""Brief generated from sealed first-run scores. Run in the document runtime."""
from pathlib import Path
import sys,csv
sys.path.insert(0,str(Path.cwd()))
from v23.common import D,O,read
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
for f,p in [('R','msyh.ttc'),('B','msyhbd.ttc')]:pm.registerFont(TTFont(f,'C:/Windows/Fonts/'+p))
ink='#163447';teal='#00786E';muted='#546779';rust='#A94423';tint='#E9F5F3';rule='#D0DDE1'
def text(x,y,s,size=10,color=ink,b=False,right=False,width=511):
    f='B' if b else 'R';s=str(s)
    size=min(size,width/max(1,pm.stringWidth(s,f,1)))
    w=pm.stringWidth(s,f,size)
    if right:x-=w
    assert size>=8 and x>=20 and x+w<577,(s,size,x,w)
    c.setFillColor(HexColor(color));c.setFont(f,size);c.drawString(x,842-y,s)
def bar(x,y,w,h,color):
    c.setFillColor(HexColor(color));c.rect(x,842-y-h,w,h,fill=1,stroke=0)
def page(i,title,sub):
    text(41,38,'UI-SCOUT    /    V23      本地视觉模型评估',10,teal,True)
    text(554,38,f'首次盲测      0{i}   /   04',9,muted,right=True)
    bar(41,52,513,1,rule);text(41,94,title,22,ink,True);text(41,121,sub,10.5,muted)
    bar(41,785,513,.8,rule);text(41,807,'Qwen3-VL-2B-Instruct     /     LoRA  ·  本地训练',9,muted)
    text(554,807,'同图同问    /    贪心解码    /    保留原始回答',9,muted,right=True)
def lines(y,rows):
    for j,s in enumerate(rows):text(42,y+j*21,s,10)
def table(y,headers,rows,positions):
    bar(41,y-17,513,25,tint)
    for i,row in enumerate([headers]+rows):
        for j,(s,x) in enumerate(zip(row,positions)):
            text(x,y+26*i,s,9.5,teal if not i else ink,not i or j==0,j>0)
        if i:bar(41,y+26*i+8,513,.5,rule)
def pct(x):return '无分母' if x is None else f'{x*100:.1f}%'

def main():
    global c
    m=read(O/'first/metrics.json')
    info=read(O/'first/integrity.json')
    p=m['public'];n=p['n'];v=p['v23'];b=p['v22']
    o=m['office']['v23'];s=v['same']
    c=Canvas(str(O/'v23-evaluation.pdf'),pagesize=(595,842))
    c.setTitle('UI-Scout v23 中文文档盲测与纠错评估');c.setAuthor('UI-Scout')
    page(1,f"公开文档首答 {v['first']} / {n} 格正确",'给定原页和行列名，整页长边上限 960 像素。两版模型使用相同的问题和贪心解码。')
    for i,(label,value,sub) in enumerate([
        ('v22 首答',pct(b['first']/n),f"{b['first']} / {n}"),
        ('v23 首答',pct(v['first']/n),f"{v['first']} / {n}"),
        ('v23 同图复核后',pct(s['correct']/n),f"{s['correct']} / {n}")]):
        x=41+175*i
        text(x,163,label,10,muted);text(x,198,value,25,teal if i else ink,True);text(x,219,sub,10,muted)
    bar(41,237,513,.8,rule)
    text(41,267,'各类输入的首答结果',14,ink,True)
    rows=[]
    for key,label in [('image_pdf','图片型 PDF'),('digital','电子 PDF 渲染'),('complex','其中多级列头'),('nonempty','非空数值'),('blank','空白与横线'),('dense','模拟密集合并行')]:
        part=m[key];count=part['n'];a=part['v22']['first'];z=part['v23']['first']
        rows.append([label,count,a,z,pct(z/count) if count else '—',f'{100*(z-a)/count:+.1f}' if count else '—'])
    table(301,['输入','题数','v22','v23','v23 正确率','变化（百分点）'],rows,[51,194,262,323,414,544])
    lines(489,[f"两版相比，v23 新答对 {p['gains']} 格，新增 {p['losses']} 个错误。多级列头和非空数值等分组有重叠。",
               f"旧数字区回归中，v22 为 {m['regression']['v22']}/120，v23 为 {m['regression']['v23']}/120。旧题及模拟题单列。"])
    text(41,552,'自主纠错是否带来净收益',14,ink,True)
    checks=[('v22 同图复核',b['same']),('v23 同图复核',s),('v23 高清直读',v['high_direct']),('v23 高清复核',v['high_check'])]
    table(586,['策略','最终正确','改对','改坏','净变化','错误修正率'],
          [[name,x['correct'],x['fixed'],x['spoiled'],f"{x['net']:+d}",pct(x['fix_rate'])] for name,x in checks],[51,230,300,365,436,544])
    lines(724,[f"程序逐题发起复核。v23 同图改对 {s['fixed']} / {s['errors']} 个真实首答错误，待查 {s['review']} 次，无法解析 {s['invalid']} 次。",
               '高清对照将长边上限调至 1,400 像素。高清直读不提供初答，两种复核均只提供各自原始初答。'])
    c.showPage()
    page(2,f"完整 PDF 办公任务通过 {o['passed']} / {o['tasks']} 份",'模型按标题和行名匹配页面、读数和识别单位。程序渲染、裁图复读、标记冲突、写入 Excel 并回读。')
    rows=[]
    for arm in ('v22','v23'):
        x=m['office'][arm]
        rows.append([arm,f"{x['page_ok']}/{x['tasks']}",f"{x['unit_ok']}/{x['tasks']}",f"{x['numeric_ok']}/{x['cells']}",
                     f"{x['passed']}/{x['tasks']}",x['review'],f"{x['escaped']}/{x['accepted']}"])
    table(167,['模型','页码','单位','数值','整份通过','待查格','错误 / 放行'],rows,[51,147,222,300,388,457,544])
    lines(255,[f"v23 待查率 {pct(o['review_rate'])}，自动放行中的错误率 {pct(o['error_among_accepted'])}。缺表测试{'已拒绝' if o['missing_rejected'] else '误匹配'}。",
               '每份复用单格题中的三格，版次由任务提供。三格、单位、出处、页码和差额均正确且未标待查才通过。',
               '程序检查公式文本并从回读数值重算差额。两次输出相同仍可能出错，使用前应核对原件。'])
    text(41,342,'逐文件读数与同图复核',14,ink,True)
    rows=[]
    for doc,x in m['by_document'].items():
        y=x['v23']['same']
        rows.append([doc,x['n'],x['v22']['first'],x['v23']['first'],y['correct'],y['fixed'],y['spoiled']])
    table(379,['文件','题数','v22 首答','v23 首答','复核后','改对','改坏'],rows,[51,156,240,324,404,476,544])
    lines(642,['首测保留所有选题，按格汇总。多题共用同一文件，八份文件的结果不能代表其他行业或版式。',
               '图片型页面按可提取字符少于 40 个划分。真值由助手对照页面录入，未经过独立人工复核。',
               '密集模拟表共用绘图程序，保留组更换词表和字体并增加行数。模拟题和真实题独立报告。'])
    bar(41,714,513,43,tint)
    text(51,741,'本地复查文件    office-tests/v23/first/    ·    failures.csv    ·    v23-office.json',10,teal,True)
    c.showPage()
    sel=info['selection'];best=sel['best']
    page(3,'训练、模型选择与上线判定','以 v22 为起点，比较秩 8 与秩 16。所有优化均在打开盲测页前完成，候选模型只用开发集排序。')
    text(41,159,'开发集    /    真实 51 格，密集模拟 24 格',14,ink,True)
    rows=[]
    for r in sel['history']:
        tag={'v22':'v22','comparison':'秩 8','full':'秩 16','refine':'错题再训练','numeric':'错题写终值'}[r['run']]
        if r['run'] in ('comparison','full'):tag+=' · '+str(r['step'])
        if r['hash']==best['hash']:tag+=' *'
        rows.append([tag,r['seen'],r['real']['first'],r['real']['same'],r['dense']['first'],r['dense']['same'],f"{100*r['score']:.2f}%"])
    table(196,['候选','输入次数','真实首答','复核后','模拟首答','复核后','综合分'],rows,[51,210,280,344,418,480,544])
    extra=info['refine']
    lines(405,['星号标记入选模型。两组等权，首答与复核等权。同分时优先少改坏、训练输入更少的候选。',
               '主训练 9,092 次输入，含同格的不同指令。4,209 个目标格中 3,063 个来自 PDF 弱标签。',
               f"两轮错题训练各用同一批首答 {extra['attempted']} 格，其中 {extra['mistakes']} 格出错，构造 {extra['samples']} 次追加输入。",
               f"所选适配器秩 {sel['settings']['rank']}，重载比对 {sel['reload']} 题一致。追加阶段排除 PDF 弱标签。"])
    text(41,504,'按预设门槛验收',14,ink,True)
    labels=[('public','公开首答 ≥90%'),('complex','多级列头 ≥85%'),('dense','密集模拟 ≥85%'),('regression','旧题 ≥117/120'),
            ('repair','同图修正 ≥40%'),('office','整份通过 ≥85%'),('escaped','放行错误 ≤2%'),('review','待查 ≤25%')]
    for i,(key,label) in enumerate(labels):
        flag=m['gates'][key];x=41+(i//4)*264;y=540+(i%4)*29
        bar(x,y-12,247,1,rule)
        text(x+5,y+6,label,10)
        text(x+238,y+6,'通过' if flag else ('未通过' if flag is False else '不可评估'),10,teal if flag else rust,True,True)
    count=sum(x is True for x in m['gates'].values())
    text(41,673,f"通过 {count} / 8 项。"+('保留桌面默认模型，v23 仅按需调用。' if count<8 else '达到本轮预设门槛。'),13,ink,True)
    lines(711,[f"隔离核验覆盖新旧 {info['audit']['documents']} 份 PDF，选中图像跨组像素重复为零，感知哈希相近 {info['audit']['near']} 对。",
               '代码和权重先冻结，再封存题目和参考答案。两版预测全部落盘后统一评分。'])
    c.showPage()
    errors=m['nonempty']['v23']['same']
    hd=v['high_direct'];hc=v['high_check']
    page(4,'同图复核没有修正非空数值错误','以下为首次预测封存后的错误分析。保留所有失败，未根据结果调整模型或修改计分。')
    text(41,161,'01    同一张图上，模型何时改变答案',14,ink,True)
    rows=[]
    for label,group in [('非空数字','nonempty'),('空白与横线','blank'),('密集模拟','dense')]:
        x=m[group]['v23']['same']
        rows.append([label,x['errors'],x['fixed'],x['wrong_kept'],x['wrong_to_wrong'],x['spoiled']])
    table(197,['项目','首答错','改对','沿用错误','改为其他错值','改坏'],rows,[51,199,267,355,463,544])
    lines(312,[f"真实页 {errors['errors']} 个非空数值首答错误，改对 {errors['fixed']} 个。同图复核的两次修正都发生在同一份表的空白格。",
               '空白格容易被填入行次编号。另有正确合计被改为分项金额、正确单价被改成相邻行单价。',
               '无法解析的回答也计错。改坏统计的是初答正确、复核错误的题目，分母与首答错不同。'])
    text(41,405,'02    更清楚的原页能带来多少帮助',14,ink,True)
    for i,(label,data) in enumerate([('960 像素首答',v['first']),('1,400 像素直读',hd['correct']),('1,400 像素复核',hc['correct'])]):
        y=442+i*30
        text(42,y,label,10,ink,True)
        bar(165,y-9,284,10,tint)
        bar(165,y-9,284*data/n,10,teal if i else muted)
        text(547,y,f'{data} / {n}   {pct(data/n)}',10,ink,True,True)
    lines(537,['两种高清方式都使用原页，模型仅在复核时看到初答。高清直读多答对 3 格。',
               '更清晰的输入对读数有帮助。把高清复核的增益全部计为自主纠错，会高估模型的能力。'])
    text(41,609,'03    四份未通过的办公任务',14,ink,True)
    lines(638,['p08    一项读到了相邻列的金额，另一项把实际数值读成空白。',
               'p17    把检测结果读成了限值。裁图后得到不同读数，程序将冲突项标为待查。',
               'p21    三项首读数值正确。单位两次分别读成万元和元，三项均转人工复核。',
               'p35    表题和单位位于上一页。模型未定位到数据页，三项均未放行。'])
    bar(41,726,513,35,tint)
    text(51,748,'14 个放行项中未发现错误。样本量有限，仍需核对原表、单位和来源页。',10,teal,True)
    c.showPage();c.save()
if __name__=='__main__':main()
