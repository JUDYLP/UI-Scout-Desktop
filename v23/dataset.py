"""Build independent real and simulated splits. Run under document Python."""
from pathlib import Path
import sys,random,collections,hashlib,re
sys.path.insert(0,str(Path.cwd()))
from PIL import Image,ImageFilter
from v22 import data as sim
from v22.doc import page_image,pdf
from v23.common import *
def page(dest,k,n):
    path=dest/f'{k}-{n}.png'
    doc=pdf.PdfDocument(D/'public'/(k+'.pdf'))
    p=doc[n-1]
    kind='image_pdf' if p.get_textpage().count_chars()<40 else 'digital'
    if not path.exists():page_image(p,1600).save(path,compress_level=2)
    p.close();doc.close()
    return path.relative_to(D).as_posix(),kind
def manual(split):
    rows=[]
    for k,n,title,u,y,cols,lines in read(D/f'labels-{split}.json'):
        require(k in read('v23/split.json')[split],'document split')
        require(1<=n,'physical PDF page')
        image,kind=page(D/split,k,n)
        for line in lines.split('|'):
            name,*vals=line.split()
            for col,v in zip(cols.split(),vals,strict=True):
                require(number(v) is not None,'numeric reference')
                rows.append(dict(image=image,kind=kind,row=name,col=col,answer=v,unit=u,year=y,title=title,doc=k,page=n,source='visual'))
    return rows
def weak():
    out=[]
    def add(i,pages,skip,name,start,cols,u='万元'):
        k=f'p{i:02d}'
        assert k in read('v23/split.json')['train']
        tables=read(D/'weak'/(k+'.json'))
        for n in pages:
            if str(n) not in tables:continue
            t=tables[str(n)][skip:]
            image,kind=page(D/'train',k,n)
            for line in t:
                label=line[name]
                if not re.search('[一-鿿]',label) or len(label)>26 or label in ('科目名称','栏次','项目'):continue
                if sum(row[name]==label for row in t)>1:
                    if not name or not line[name-1].isdigit():continue
                    label=line[name-1]+label
                for j,col in enumerate(cols.split(),start):
                    if j>=len(line):continue
                    raw=line[j]
                    if col=='_' or number(raw) is None or len(raw)>18:continue
                    out.append(dict(doc=k,page=n,image=image,row=label,col=col,unit=u,raw=raw,answer=raw.replace(',','').replace('%',''),kind=kind,source='weak_pdf'))
    a='本年收入合计 财政拨款收入 _ 事业收入 经营收入 _ 其他收入'
    b='本年支出合计 基本支出 项目支出'
    c='本年支出/小计 本年支出/基本支出 本年支出/项目支出'
    d='合计 基本支出/小计 基本支出/人员经费 基本支出/公用经费 项目支出'
    add(6,[10],1,1,2,'合计 基本支出 项目支出')
    add(6,[12],3,1,2,'2024年执行数/执行数 _ 2025年预算数/年初预算数/小计 2025年预算数/基本支出 2025年预算数/项目支出')
    add(6,[13],2,1,2,'2025年基本支出/合计 2025年基本支出/人员经费 2025年基本支出/公用经费')
    add(7,[8,9],3,3,4,'收入预算/合计 收入预算/财政拨款收入 收入预算/事业收入 _ 收入预算/其他收入','元')
    for n,word in [(10,'支出预算'),(15,'一般公共预算支出')]:
        add(7,[n,n+1],3,3,4,' '.join(word+'/'+s for s in ['合计','基本支出','项目支出']),'元')
    add(11,[2],1,0,1,'年初账面余额 本年增加额 本年减少额 期末账面余额','元')
    add(11,[4],1,0,1,'上年累计数 本年累计数','元')
    for i,p1,p2,p3,skip,name in [(19,[8],[9],[],5,1),(22,[7],[8],[10],3,3),(26,[10],[12],[15],3,1),(28,range(10,15),range(15,20),range(21,26),3,1)]:
        add(i,p1,skip,name,name+1,a)
        add(i,p2,skip,name,name+1,b)
        add(i,p3,skip,name,name+1,c)
    add(19,[11],5,1,2,'本年支出/小计 基本支出/小计 基本支出/人员经费 基本支出/公用经费 本年支出/项目支出')
    for i,n,s in [(22,11,2),(26,16,2),(28,26,2),(33,19,1)]:
        target='金额' if i==26 else '决算数'
        for j in [1,4,7]:add(i,[n],s,j,j+1,('人员经费/' if j==1 else '公用经费/')+target)
    add(33,[14,15],3,1,2,b)
    add(36,[10],4,1,2,'预算数 其中/基本支出 其中/项目支出')
    add(40,range(31,36),3,1,2,d)
    add(40,range(37,41),4,1,2,d)
    add(40,range(41,44),3,1,2,'本年一般公共预算基本支出/合计 本年一般公共预算基本支出/人员经费 本年一般公共预算基本支出/公用经费')
    add(40,range(47,58),4,1,2,'总计 本年收入/合计 本年收入/一般公共预算 本年收入/政府性基金预算 _ 本年收入/财政专户管理资金 本年收入/单位资金 上年结转结余/合计')
    add(42,[31,32],3,1,2,'部门预算/合计 公共预算拨款/小计 _ 部门预算/政府性基金拨款 部门预算/事业收入 部门预算/事业单位经营收入','元')
    add(42,[34,39],1,1,2,'合计 人员经费支出 公用经费支出','元')
    add(42,[36,37,41,42],1,1,4,'合计 人员经费支出 公用经费支出','元')
    return out
def artificial(split,rng):
    sim.GROUPS['dev']=('舟山 太原 鄂州 龙岩 柳州 贵港','复印 运输 值班','春季 夏季 冬季','费用 补贴 津贴')
    sim.GROUPS['blind']=('南充 漳州 延安 包头 常德 南宁 湛江 芜湖','电力 水务 环保 园林','第一组 第二组 第三组 第四组','批发 零售 出口 进口')
    rows=[]
    count={'train':76,'dev':4,'blind':8}[split]
    for i in range(count):
        im,cells=sim.grid(split,300+i,rng,dense=True)
        image=f'{split}/grid-{i}.png';im.save(D/image)
        for r in rng.sample(cells,{'train':12,'dev':6,'blind':10}[split]):
            rows.append(dict(r,image=image,source='synthetic',kind='dense'))
    return rows
def corrupt(r,group,rng):
    vals=[s for s in group if number(s['answer'])!=number(r['answer'])]
    near=[s for s in vals if s['col']==r['col'] or s['row']==r['row']]
    if vals and (rng.random()<.65 or r['answer']=='空'):return rng.choice(near or vals)['answer']
    a=r['answer']
    if a=='空':return '0'
    digit=rng.choice([i for i,x in enumerate(a) if x.isdigit()])
    return a[:digit]+str((int(a[digit])+rng.randint(1,9))%10)+a[digit+1:]
def make(split):
    if split=='blind':
        require((D/'frozen.json').is_file() and not (D/'test_lock.json').exists(),'freeze order')
    dest=D/split;dest.mkdir(exist_ok=False)
    rng=random.Random(SEED+['train','dev','blind'].index(split))
    rows=manual(split)
    if split=='train':
        rows+=weak()
        for r in read(ROOT/'training/v22/retry1/used.json'):
            if r['kind'] not in ['digital','image_pdf'] or r.get('mode'):continue
            assert r['image'].startswith('train/')
            rows.append(dict(r,image='../v22/'+r['image'],source='v22_train'))
    rows+=artificial(split,rng)
    identities=collections.Counter((r['image'],r['row'],r['col']) for r in rows)
    if split=='train':rows=[r for r in rows if identities[r['image'],r['row'],r['col']]==1]
    else:require(max(identities.values())==1,'duplicate question')
    grouped=collections.defaultdict(list)
    for r in rows:
        require(number(r['answer']) is not None,'invalid label')
        grouped[r['image']].append(r)
    if split=='train':
        packs=[]
        for image,group in grouped.items():
            qa=[]
            for j,r in enumerate(group):
                q=ask(r['row'],r['col']);ans=r['answer']
                qa.append(dict(q=q,answer=ans,mode='read'))
                keep=rng.random()<.38
                guess=ans if keep else corrupt(r,group,rng)
                require((number(guess)==number(ans))==keep,'bad corruption')
                qa.append(dict(q=revise(q,guess),answer='留' if keep else '改'+ans,mode='keep' if keep else 'change',guess=guess))
                if j%9==0 and r.get('unit') and r['source']!='v22_train':
                    qa.append(dict(q=unit(r['row'],r['col']),answer=r['unit'],mode='unit'))
            rng.shuffle(qa)
            for j in range(0,len(qa),8):
                packs.append(dict(image=image,kind=group[0]['kind'],qa=qa[j:j+8]))
        for r in read(ROOT/'training/v22/retry1/used.json'):
            if r['kind']=='v21_train' and not any(p['image']=='../v22/'+r['image'] and p['qa'][0]['q']==r['q'] for p in packs):
                packs.append(dict(image='../v22/'+r['image'],kind='old',qa=[dict(q=r['q'],answer=r['answer'],mode='old')]))
        rng.shuffle(packs)
        save(dest/'packs.json',packs)
        print(len(packs),collections.Counter(a['mode'] for p in packs for a in p['qa']))
    else:
        save(dest/'input.json',[dict(image=r['image'],q=ask(r['row'],r['col'])) for r in rows])
    save(dest/'gold.json',rows)
    images=set(grouped)
    if split=='train':images.update(p['image'] for p in packs)
    save(dest/'hash.json',{x:sha(D/x) for x in sorted(images)})
    print(split,len(rows),collections.Counter(r['source'] for r in rows))
if __name__=='__main__':
    for split in sys.argv[1:]:make(split)
