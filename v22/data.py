"""Document runtime. Truth is never part of a model input manifest."""
import random, io, sys, hashlib, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from v22.doc import D,save,load,pdf,page_image
sys.path.insert(0,str(Path.cwd()))
from v22.core import ask,check,number,sha,require
GROUPS={
    'train':('华北 华中 华南 华东 西部 东部 南区 北区 南部 西南 东北 江南 苏州 成都 南京 青岛 长沙 天津','配送 仓储 零售 运输 门店 采购 运维 物流 管理 业务','上年 本年 去年 今年 一季度 二季度 三季度 四季度 上半年 下半年','收入 支出 预算 决算 数量 金额 合计 实际 计划'),
    'dev':('济南 合肥 烟台 徐州 无锡 海口','租赁 客服 销售 生产','一月 二月 三月','成本 营收 利润'),
    'blind':('宁波 桂林 南通 贵阳 济宁 嘉兴 昆明 银川 绍兴 大连 洛阳 重庆','维修 装配 工程 材料 能源 设备 外包 安装','期初 期末 年初 年末 上期 本期','流入 流出 增加 减少 结余 发生额')}
def grid(split,i,rng,dense=False):
    a,b,c,d=[s.split() for s in GROUPS[split]]
    g=rng.choice([2,3,4]); h=rng.choice([2,3])
    j=rng.choice([2,3]); k=2 if j==3 else rng.choice([2,3])
    if split=='blind':g,h,j,k=[(3,3,2,3),(4,2,3,2)][i%2]
    if dense:g,h,j,k=(5,3,3,3) if split!="blind" else (6,3,3,3)
    groups=rng.sample(a,g); types=rng.sample(b,h)
    periods=rng.sample(c,j); fields=rng.sample(d,k)
    if split=='blind' and not dense:periods=['期初 期末','年初 年末','上期 本期'][i%3].split() if j==2 else ['期初','本期','期末']
    w=rng.randint(97,120); ht=rng.randint(33,49)
    top=rng.randint(70,116); left=rng.randint(18,52); x0=left+152
    if dense:ht=rng.randint(31,36)
    W=x0+w*j*k+left; H=top+(g*h+2)*ht+rng.randint(49,110)
    im=Image.new('L',(W*2,H*2),rng.randint(240,255)); dr=ImageDraw.Draw(im)
    f=rng.choice(['msyh.ttc','simhei.ttf','simsun.ttc']) if split!='blind' else 'simfang.ttf'
    def font(size):return ImageFont.truetype('C:/Windows/Fonts/'+f,size*2)
    normal=font(rng.randint(16,19)); title=font(24)
    line=rng.randint(50,145)
    def cell(x,y,u,v,s,fill=None):
        dr.rectangle([x*2,y*2,(x+u)*2,(y+v)*2],fill=fill,outline=line,width=2)
        dr.text((x*2+u,y*2+v),s,font=normal,anchor='mm',fill=20)
    pct=i%9==0
    unit='%' if pct else rng.choice(['元','万元','件','吨'])
    dr.text((W,top-4),'分项统计明细表',font=title,anchor='mm',fill=10)
    dr.text(((W-left)*2,top*2-28),'单位：'+unit,font=normal,anchor='rm',fill=20)
    tint=rng.choice([218,232,None])
    cell(left,top,152,ht*2,'地区 / 项目',tint)
    for m,p in enumerate(periods):
        cell(x0+w*m*k,top,w*k,ht,p,tint)
        for n,t in enumerate(fields):cell(x0+w*(m*k+n),top+ht,w,ht,t,tint)
    records=[]
    for row in range(g*h):
        y=top+(2+row)*ht
        if row%h==0:cell(left,y,76,h*ht,groups[row//h])
        cell(left+76,y,76,ht,types[row%h])
        for col in range(j*k):
            x=x0+w*col
            val=rng.randint(-1300,9999 if pct else 99876)
            s=f'{val/100:.2f}%' if pct else rng.choice([str(val),f'{val:,}',f'{val/10:.1f}'])
            if rng.random()<.055:s=rng.choice(['','—'])
            cell(x,y,w,ht,s)
            records.append(dict(row=groups[row//h]+'/'+types[row%h],col=periods[col//k]+'/'+fields[col%k],answer=s.replace(',','').rstrip('%') if s not in ('','—') else '空',raw=s,unit=unit,box=[x,y,x+w,y+ht],merged=True,kind='sim',doc=f'{split}-{i}',page=1))
    dr.text((left*2,(y+ht+20)*2),'注：横线表示未填报。',font=normal,anchor='lm',fill=45)
    im=im.resize((W,H),Image.Resampling.LANCZOS)
    arr=np.asarray(im,dtype=float)+np.random.default_rng(rng.randrange(2**32)).normal(0,rng.uniform(1,9),(H,W))
    im=Image.fromarray(np.clip(arr,0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(rng.uniform(0,.67)))
    buffer=io.BytesIO()
    im.save(buffer,'JPEG',quality=rng.randint(47,93))
    return Image.open(buffer).convert('RGB'),records
def real(split,source):
    result=[]
    for key,page,title,unit,year,cols,rows in source:
        assert key in load('v22/split.json')[split]
        f=D/'public'/(key+'.pdf')
        doc=pdf.PdfDocument(f);p=doc[page-1]
        kind='image_pdf' if p.get_textpage().count_chars()<40 else 'digital'
        im=page_image(p,1400)
        name=f'{split}/{key}-{page}.png'
        im.save(D/name);p.close();doc.close()
        for r in rows.split('|'):
            row,*values=r.split()
            for col,ans in zip(cols.split(),values,strict=True):
                assert number(ans) is not None
                result.append(dict(doc=key,page=page,image=name,title=title,unit=unit,year=year,kind=kind,row=row,col=col,answer=ans,merged='/' in row))
    return result
def make(split):
    dest=D/split
    dest.mkdir(exist_ok=False)
    rng=random.Random({'train':22031,'dev':22044,'blind':22095}[split])
    labels=[];samples=[]
    for i in range({'train':104,'dev':8,'blind':8}[split]):
        im,grid_rows=grid(split,i,rng)
        name=f'{split}/sim{i}.png';im.save(D/name)
        for a in rng.sample(grid_rows,{'train':6,'dev':5,'blind':20}[split]):
            other=rng.choice([b for b in grid_rows if (b['row']==a['row'] or b['col']==a['col']) and b['answer']!=a['answer']])
            rec=dict(a,image=name);labels.append(rec)
            if split=='train' and rng.random()<.37:
                guess=rng.choice([a,other])['answer']
                samples.append(dict(rec,q=check(ask(a['row'],a['col']),guess),mode='recheck'))
    source=load('v22/real.json')[split] if split!='blind' else load(D/'annotation.json')
    actual=real(split,source)
    labels.extend(actual)
    for a in labels:
        a['q']=ask(a['row'],a['col'])
    if split=='train':
        for a in actual:
            options=[x for x in actual if x['doc']==a['doc'] and x['answer']!=a['answer']]
            samples.append(dict(a,q=check(a['q'],rng.choice([rng.choice(options),a])['answer']),mode='recheck'))
        old=load('training/v21/train/tasks.json')
        for r in rng.sample(old,144):
            samples.append(dict(image='../v21/train/ready/'+r['image'],q=f"这是{r['nrows']}行、{r['ncols']}列的数据区。"+r['prompt'],answer=r['answer'],kind='v21_train'))
        save(dest/'samples.json',labels+samples)
    save(dest/'gold.json',labels)
    save(dest/'input.json',[{k:r[k] for k in ('q','image')} for r in labels])
    save(dest/'images.json',{n:sha(D/n) for n in sorted({r['image'] for r in labels+samples})})
    print(split,len(labels),len(actual),len(labels+samples))
if __name__=='__main__':
    for s in sys.argv[1:]:make(s)


