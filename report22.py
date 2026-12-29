"""Brief generated from sealed first-run scores. Run in the document runtime."""
from pathlib import Path
import sys,csv
sys.path.insert(0,str(Path.cwd()))
from v22.core import D,O,read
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
    text(41,38,'UI-SCOUT    /    V22      本地视觉模型评估',10,teal,True)
    text(554,38,f'首次盲测      0{i}   /   02',9,muted,right=True)
    bar(41,52,513,1,rule);text(41,94,title,22,ink,True);text(41,121,sub,10.5,muted)
    bar(41,785,513,.8,rule);text(41,807,'Qwen3-VL-2B-Instruct     /     LoRA  ·  Rank 8',9,muted)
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
    base=O/'first';m=read(base/'metrics.json');p=m['public']
    v=p['v22'];n=p['n'];o=read(base/'v22-office.json');prior=read(base/'v21-office.json')
    old=list(csv.DictReader((base/'regression.csv').open(encoding='utf-8-sig')))
    reg=sum(r['v22_ok']=='True' for r in old)
    c=Canvas(str(O/'v22-evaluation.pdf'),pagesize=(595,842))
    c.setTitle('UI-Scout v22｜中文文档视觉评估');c.setAuthor('UI-Scout')
    page(1,f"中文公开文档整页直读，答对 {v['first']} / {n} 格",'给定正确页、中文行名和表头路径。只看整页像素，不提供数字区坐标、文字层或参考值。')
    for i,(arm,name) in enumerate([('base','原始底座'),('v21','v21 适配器'),('v22','v22 适配器')]):
        x=41+i*176;value=p[arm]['first']
        text(x,162,name,10,muted);text(x,198,pct(value/n),25,teal if i==2 else ink,True);text(x,219,f'{value} / {n}',10,muted)
    bar(41,239,513,.7,rule)
    text(41,270,'01    哪些输入读得更准',14,ink,True)
    rows=[]
    for k,label in [('image_pdf','图片型 PDF'),('digital','电子 PDF 渲染'),('public_complex','其中多级列头'),('sim','模拟扫描 · 常规'),('dense','模拟扫描 · 密集')]:
        if k in m:
            q=m[k];rows.append([label,q['n'],q['base']['first'],q['v21']['first'],q['v22']['first'],f"{q['gain_pp']:+.1f}"])
    table(304,['组别','题数','底座','v21','v22','变化（百分点）'],rows,[51,205,278,344,412,544])
    lines(479,[f"公开文档中，v22 相比 v21 改对 {p['improved']} 格，新增 {p['lost']} 个错误，净变化 {p['gain_pp']:+.1f} 个百分点。",
                '公开文档多级列头提升 9.88 个百分点，未达到 10 个百分点。模拟表共用绘制程序，单独计分。',
                f'旧数字区回归为 {reg}/120，v21 为 113/120。旧题已公开，不能并入新盲测。'])
    text(41,563,'02    让模型自己判断是否更改',14,ink,True)
    table(598,['策略','正确数','改对','改错'],[['首答',v['first'],'—','—'],['每题都复读',v['second'],v['fixed'],v['spoiled']],['模型判错后才采纳复读',v['gated'],v['gate_fixes'],v['gate_spoils']]],[51,305,425,544])
    lines(719,[f"模型要求更改 {v['triggers']} 格，其中 {v['true_alerts']} 格首答确实错了。模型看不到标准答案或第二次回答。",'程序负责发起判错和复读，判错只看原图和初答。不同题共用同一页，结果不宜外推。'])
    c.showPage()
    page(2,f"完整办公任务通过 {o['passed']} / {o['tasks']} 份",'输入为完整 PDF 和指定表、列及三行的任务。模型匹配页面、识别单位和读数，程序写入并回读工作簿。')
    text(41,163,'03    逐文件检查',14,ink,True)
    table(195,['文件','选中页','页码','读数正确','单位','待复核','整份'],[[r['doc'],r['page'] or '—','对' if r['page_ok'] else '错',str(sum(r['read']))+'/3','对' if r['unit_ok'] else '错',sum(r['review']),'通过' if r['passed'] else '失败'] for r in o['details']],[51,165,230,323,391,467,543])
    lines(443,[f"相同流程下，v21 通过 {prior['passed']}/{prior['tasks']} 份。v22 找对 {o['page_ok']} 页，缺表反例{'正确停止' if o['missing_rejected'] else '误选了页面'}。",
               f"v22 全页读对 {o['numeric_ok']}/{o['cells']} 个数字。程序换图复读答对 {o['focused_ok']}/{o['cells']}，不一致时保留初值。",
               f"待复核 {o['review']}/{o['cells']}（{pct(o['review_rate'])}）。自动接受 {o['accepted']} 格，错误 {o['escaped']} 格，错误率 {pct(o['error_among_accepted'])}。",
               '版次取自指令。程序回读差额公式并按输入独立复算，没有调用桌面 Excel 计算或操作窗口。'])
    text(41,557,'04    训练与证据边界',14,ink,True)
    lines(588,['沿用 v21 权重，只更新语言层的 1,605,632 个参数。一次完整遍历，峰值显存约 8.04 GiB。',
               '1,537 次训练输入中，模拟表 1,049 次，中文真实文档 296 次，旧训练回放 192 次。',
               '实际训练使用 4 份新公开文件，其中扫描页仅 44 次输入，训练中另含电子文档弱标签。',
               '开发集 4 份和保留集 8 份与训练文件分开。真实题由同一助手看图拟定，未经独立人员复核。'])
    bar(41,683,513,85,tint)
    text(54,705,'单位误读与首测后回放',11,teal,True)
    text(54,728,'g03 的“万元”被当作“元”，三格错误放行。另做表头复核回放，自动接受 14 格，未见错误。',9.6)
    text(54,749,'待查量也从 1 格升至 10 格，整份通过降至 4/8。这是看过错题后的工具调整，保留原默认模型。',9.6)
    c.showPage();c.save()
if __name__=='__main__':main()
