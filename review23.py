"""Read-only local viewer of the scored answers. No model or network calls."""
from v23.common import *
import csv,base64,sys,json
def build(split,run):
    out=O/run
    rows=list(csv.DictReader((out/'answers.csv').open(encoding='utf-8-sig')))
    labels=read(D/split/'gold.json')
    images={}
    for i,(r,label) in enumerate(zip(rows,labels,strict=True)):
        assert label['answer']==r['answer'] and label['image']==r['image']
        r['no']=i+1
        r['changed']=number(r['v23_same_value']) is not None and number(r['v23_first'])!=number(r['v23_same_value'])
        r['box']=label.get('box')
        r['title']=label.get('title','分项统计明细表')
        if r['image'] not in images:images[r['image']]=base64.b64encode((D/r['image']).read_bytes()).decode('ascii')
    name='盲测' if split=='blind' else '开发集'
    html=template.replace('@@name@@',name).replace('@@data@@',json.dumps([rows,images],ensure_ascii=False).replace('<',r'\u003c'))
    (out/'review.html').write_text(html,encoding='utf8')
template="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>UI-Scout v23 · @@name@@复核</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#153345;background:#f2f5f6;font:15px/1.55 'Microsoft YaHei',sans-serif}
header{background:#123348;color:white;padding:15px 2.2vw;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
header b{font-size:18px}header small{color:#abd6d7}main{display:grid;grid-template-columns:350px minmax(0,1fr);gap:16px;padding:16px}
aside,section{background:white;border:1px solid #d9e4e7;border-radius:8px;min-width:0}aside{padding:20px}section{padding:12px}
label{font-size:12px;color:#587082}select,button{font:inherit;color:inherit;border:1px solid #b4c9ce;border-radius:5px;background:white;padding:6px 10px}
button:hover{background:#e2f5f0;cursor:pointer}select{width:100%;margin:3px 0 10px}
h2{font-size:19px;margin:14px 0 4px}h3{font-size:15px;margin:4px 0 20px;color:#007364}
nav{display:flex;align-items:center;justify-content:space-between;gap:6px}hr{border:0;border-top:1px solid #d8e4e6;margin:18px 0}
#case{overflow-wrap:anywhere}#sheet{max-height:calc(100vh - 170px);overflow:auto;background:#dfe6e9;margin-top:9px}
canvas{display:block;margin:auto;max-width:100%;background:white}canvas.zoom{max-width:none}small,aside p{color:#5b7281;font-size:13px}
dl{margin:0}dt,dd{margin:0;padding:7px 0;border-top:1px solid #edf0f1}dt{float:left;color:#466372}dd{text-align:right;font-weight:bold;font-variant-numeric:tabular-nums}
.bad{color:#b14322}.good{color:#007565}#mask{font-size:13px}#pager{font-variant-numeric:tabular-nums}
@media(max-width:800px){main{grid-template-columns:1fr;padding:8px}#sheet{max-height:80vh}aside{padding:14px}}
</style>
<header><b>UI-Scout　/　v23　 ·　@@name@@逐题复核</b><small>仅本地查看　 ·　← → 切换题目</small></header>
<main><aside>
<label>输入来源<select id="kind"><option value="real">公开 PDF</option><option value="image_pdf">图片型 PDF</option><option value="digital">电子 PDF</option><option value="dense">密集模拟表</option><option value="all">所有输入</option></select></label>
<label>筛选条件<select id="filter"><option value="miss">v23 首答错误</option><option value="all">所有题目</option><option value="fixed">v23 改对 v22 错题</option><option value="lost">v23 新增错误</option><option value="changed">同图复核数值有变化</option><option value="spoil">同图复核改错</option><option value="repair">同图复核改对</option><option value="gate">高清复核改对</option></select></label>
<nav><button id="prev">上一题</button><span id="pager"></span><button id="next">下一题</button></nav><hr>
<div id="case"><small id="meta"></small><h2 id="row"></h2><h3 id="col"></h3><dl id="values"></dl><p id="decision"></p></div>
<small>同图复核只看到原图、问题和初答。高清直读没有初答提示。本页仅展示读数，不包含自动找页或工作簿结果。</small>
</aside>
<section><nav><b id="title"></b><button id="zoom">原始大小</button></nav><div id="sheet"><canvas id="pic"></canvas></div><p id="mask"></p></section></main>
<script>
const [rows,images]=@@data@@;
const $=id=>document.getElementById(id);
let ids=[],idx=0,stamp=0;
function matches(r){
 const a=r.v22_first_ok==='True',b=r.v23_first_ok==='True',c=r.v23_same_ok==='True';
 const k=$('kind').value;
 if(k!=='all'&&k!==r.kind&&!(k==='real'&&['digital','image_pdf'].includes(r.kind)))return false;
 return {all:true,miss:!b,lost:a&&!b,fixed:!a&&b,changed:r.changed,spoil:b&&!c,repair:!b&&c,gate:!b&&r.v23_high_check_ok==='True'}[$('filter').value];
}
function render(){
 let token=++stamp;
 const r=ids[idx];$('pager').textContent=(r?idx+1:0)+' / '+ids.length;$('case').hidden=!r;$('sheet').hidden=!r;
 $('prev').disabled=$('next').disabled=$('zoom').disabled=!r;
 $('title').textContent=r?r.title:'没有符合条件的题目';$('mask').textContent='';if(!r)return;
 $('meta').textContent='#'+r.no+'　'+r.doc+'　·　第 '+r.page+' 页';
 $('row').textContent=r.row;$('col').textContent=r.col+'　('+r.unit+')';
 $('values').replaceChildren();
 for(const [field,label] of [['answer','参考值'],['v22_first','v22 首答'],['v23_first','v23 首答'],['v23_same','同图复核原文'],['v23_same_value','同图最终值'],['v23_high_direct','高清直读'],['v23_high_check','高清复核原文']]){
  let dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=label;dd.textContent=r[field]||'未回答';
  const key=field.replace('_value','');
  if(key!=='answer'){const ok=r[key+'_ok']==='True';dd.className=ok?'good':'bad';dd.textContent=(ok?'✓ ':'× ')+dd.textContent}
  $('values').append(dt,dd)
 }
 $('decision').textContent='同图复核　'+({keep:'保留',change:'修改',review:'待查',invalid:'无法解析'}[r.v23_same_action]);
 $('mask').textContent=r.box?'橙框为模拟数据的参考位置。模型作答时看不到此框。':'完整原页。无人工单元格框，按左侧的行名和表头路径核对。';
 const img=new Image();img.onload=()=>{if(token!==stamp)return;const c=$('pic');c.width=img.width;c.height=img.height;const g=c.getContext('2d');g.drawImage(img,0,0);if(r.box){let [x,y,u,v]=r.box;g.strokeStyle='#ef6014';g.lineWidth=3;g.strokeRect(x,y,u-x,v-y)}$('sheet').scrollTo(0,0)};img.src='data:image/png;base64,'+images[r.image]
}
function filter(){ids=rows.filter(matches);idx=0;render()}
function move(n){if(ids.length){idx=(idx+n+ids.length)%ids.length;render()}}
$('kind').onchange=$('filter').onchange=filter;$('next').onclick=()=>move(1);$('prev').onclick=()=>move(-1);
$('zoom').onclick=()=>{$('zoom').textContent=$('pic').classList.toggle('zoom')?'适应宽度':'原始大小'};
document.onkeydown=e=>{if(e.target.tagName!=='SELECT'&&['ArrowLeft','ArrowRight'].includes(e.key))move(e.key==='ArrowLeft'?-1:1)};filter()
</script></html>"""
if __name__=='__main__':build('blind','first')
