/* Render the unannotated pixels near both endpoints for evidence review. */
const {chromium}=require('playwright'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.SCOUT_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking']});
 try{
  const page=await browser.newPage({viewport:{width:1200,height:700},offline:true});
  await page.goto(pathToFileURL(path.resolve('office-tests/v24/review.html')).href);
  await page.waitForFunction(()=>document.getElementById('screen').width>300);
  await page.evaluate(async()=>{
    const samples=data.pro01.filter(x=>x.model==='v3'&&x.arm==='E'&&x.correct!==x.initial_ok&&x.id!=='linux_common_linux-000-en');
    document.body.replaceChildren();
    for(const s of samples){
      const image=new Image();
      image.src='../../eval-v24/'+s.image.split('/').map(encodeURIComponent).join('/');
      await image.decode();
      const line=document.createElement('div');line.textContent=s.id+'  /  '+s.q+'  ·  左为初答中心，右为复核中心';document.body.append(line);
      for(const [x,y] of [s.initial,s.point]){
        const c=document.createElement('canvas');c.width=590;c.height=144;c.style='display:inline;width:590px;margin-right:6px;background:#aaa';
        const ctx=c.getContext('2d');ctx.drawImage(image,295-Math.round(x),72-Math.round(y));
        document.body.append(c);
      }
    }
  });
  await page.screenshot({path:'eval-v24/case-audit.png',fullPage:true})
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
