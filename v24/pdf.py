"""Stage snapshot for the 493-inference interruption. Does not load torch."""
from .core import *
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
def emit():
    assert json.loads((R/'progress.json').read_bytes())['actual_inferences']==493
    for face,key,f in [('R','SCOUT_FONT','msyh.ttc'),('B','SCOUT_FONT_BOLD','msyhbd.ttc')]:
        fonts.registerFont(TTFont(face,os.getenv(key,'C:/Windows/Fonts/'+f)))
    pdf=Canvas(str(R/'v24-interim.pdf'),pagesize=(595,842))
    pdf.setTitle('UI-Scout v24 · GUI 定位阶段评估')
    ink='#123248'
    green='#006d62'
    muted='#496174'
    def box(x,y,w,h,c):
        pdf.setFillColor(HexColor(c))
        pdf.rect(x,842-y-h,w,h,fill=1,stroke=0)
    def txt(x,y,s,size=11,col=ink,b=False,width=509):
        face='B' if b else 'R'
        size=min(size,width/max(1,fonts.stringWidth(s,face,1)))
        assert size>=8.2 and x+fonts.stringWidth(s,face,size)<=557,(s,size)
        pdf.setFont(face,size)
        pdf.setFillColor(HexColor(col))
        pdf.drawString(x,842-y,s)
    def head(i,title,sub):
        box(0,0,595,7,green)
        txt(43,43,'UI-SCOUT    /    24      视觉定位研究',11,green,True)
        txt(438,43,f'阶段评估      0{i}  /  03',10,muted)
        box(43,56,509,1,'#cedce3')
        txt(43,100,title,23,ink,True)
        txt(43,129,sub,10.6,muted)
        box(43,783,509,1,'#cedce3')
        txt(43,807,'离线截图评测     /     未执行真实点击     /     493 条模型推理记录     /     其余实验待恢复',9,muted)
    def para(y,title,lines):
        txt(43,y,title,14,green,True)
        for i,line in enumerate(lines):txt(43,y+27+i*21,line,10.5)
    def tab(y,widths,rows):
        for i,row in enumerate(rows):
            top=y+i*34
            box(43,top,509,33,ink if not i else '#edf5f6' if i%2 else '#f5f8fa')
            x=43
            for w,s in zip(widths,row,strict=True):
                txt(x+9,top+22,s,10.5,'#ffffff' if i==0 else ink,i==0,w-15)
                x+=w
    head(1,'统一输入下，模型排名仍不确定','ScreenSpot-Pro  ·  26 张截图，52 条中英文配对指令，长边上限 960。')
    tab(162,[159,77,83,63,63,64],[
        ['模型','命中','准确率','中文','英文','无效'],
        ['Qwen3-VL-2B','5 / 52','9.6%','2','3','29'],
        ['UI-Scout v3','9 / 52','17.3%','5','4','0'],
        ['GUI-Owl-1.5-2B','5 / 52','9.6%','3','2','0'],
        ['UI-Scout v23','7 / 52','13.5%','3','4','0']])
    para(381,'相差四题，证据仍不足',[
        'v3 单独命中 5 题，GUI-Owl 单独命中 1 题。v3 高 7.69 个百分点，按软件聚类的',
        '95% 区间约为 −1.9 至 19.2 个百分点，双侧置换检验 p = 0.375。',
        '各模型中英文均只差 1 题，配对检验未发现显著下降。小样本也无法证明两种语言等效。'])
    para(510,'输出格式影响了比较',[
        '底座有 29 条无效输出。例如需求为一个点击点时，模型返回了 [467, 454, 594, 875]。',
        '依照冻结协议计为失败。没有把四元组转成中心点，或据此推断模型没有看懂界面。'])
    para(620,'样本边界',[
        '每个软件来源文件固定抽取 1 条，两种语言共享原图。截图先按内容摘要核对。',
        '全量 1,581 个文件对应 1,551 个不同摘要。首轮 26 张图互不重复。',
        'v3 原配置和 GUI-Owl 官方配置适配尚待测量。当前数字不代表全量榜单。'])
    pdf.showPage()
    head(2,'提高分辨率的收益与成本','仅比较 v3 已跑齐全部非原始配置的 20 张图、40 条指令。此处基线分母与前页不同。')
    vals=json.loads((R/'pro01/matched.json').read_bytes())
    labels=['全图 960','全图 1400','全图 1920','局部独立','双图联合','局部含初答','条件放大','同图含初答','高清含初答']
    rows=[['策略','命中','准确率','视觉 Token','均值 ms','P95 ms']]
    for name,x in zip(labels,vals,strict=True):
        rows.append([name,str(x['hits'])+'/40',f"{100*x['accuracy']:.1f}%",str(round(x['tokens'])),str(round(x['ms'])),str(round(x['p95']))])
    tab(158,[120,63,76,94,77,79],rows)
    para(542,'单次高清预测在当前截面命中最多',[
        '1920 相对 960 多命中 6 题，平均多耗时 671 ms。差异检验 p = 0.189，仍需补样。',
        '1400 平均耗时约 0.96 秒。单次 1920 峰值分配约 4,660 MiB。',
        '测量设备为 RTX 5070 Ti Laptop 12 GB。显存只统计 PyTorch 分配，时延不含读盘。'])
    para(672,'裁剪与路由',[
        '局部图取自原始截图，裁剪中心仅由初答决定。复核成本计入初答，双图使用末图坐标。',
        '条件放大复用既有输出，当前未显示延迟优势。所有原始失败与未配齐记录另行保存。'])
    pdf.showPage()
    head(3,'如何区分修正与重复初答','复核由程序触发。没有环境反馈，也没有测量模型能否自主决定何时复核。')
    tab(156,[150,74,74,100,111],[['策略','修复','改坏','净增题数','最终命中']]+[[n,str(x['fixed']),str(x['broken']),str(x['fixed']-x['broken']),str(x['hits'])+'/40'] for n,x in zip(labels,vals) if x['arm'] in ('B','C','E','same','high')])
    para(405,'初答提示尚无稳定增益',[
        '同图提供初答没有净提升。高清含初答比独立高清少命中 1 题。局部组有无初答同为 8 题。',
        '匹配视图能控制图像信息量，但提示措辞也随之变化，不能据此确认锚定效应。',
        '坐标偏离还不足以区分语义、相邻控件与精度问题。缺乏证据的案例保留为原因待定。'])
    para(540,'下一步',[
        '先补齐 v3、GUI-Owl 视觉对照和原配置，再独立报告 ScreenSpot-v2 与 VenusBench-GD。',
        '暂不换底座，不新开训练或付费算力。候选研究方向为有效目标像素、初答锚定和置信度校准。'])
    para(652,'复核入口',[
        'V24_PROTOCOL.md 记录抽样和计分。pro01/ 内提供逐题结果、配对检验和分组表。',
        'review.html 可本地查看原图、真实框、初答、复核点与裁剪范围。完整原文在 eval-v24。',
        'Windows 测试 8 项通过，WSL2 Ubuntu 通过 5 项、跳过 3 项。未进行云端验证。'])
    pdf.showPage()
    pdf.save()
if __name__=='__main__':emit()
