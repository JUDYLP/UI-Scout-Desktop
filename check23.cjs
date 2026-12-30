const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
  const run='first';
  const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking']});
  try{
    const page=await browser.newPage({viewport:{width:1200,height:800},offline:true});
    const errors=[];page.on('pageerror',e=>errors.push(String(e)));
    await page.goto(pathToFileURL(path.resolve('office-tests/v23/'+run+'/review.html')).href);
    await page.waitForFunction(()=>document.getElementById('pic').width>300,null,{timeout:5000});
    await page.screenshot({path:'training/v23/'+run+'-view.png'});
    const before=await page.locator('#meta').innerText();
    await page.locator('#next').click();
    if(before===await page.locator('#meta').innerText())throw Error('navigation');
    await page.locator('#filter').selectOption('all');
    await page.locator('#kind').selectOption('all');
    const total=await page.locator('#pager').innerText();
    if(total!=='1 / '+JSON.parse(require('node:fs').readFileSync('training/v23/blind/input.json','utf8')).length)throw Error('total '+total);
    const scores=JSON.parse(require('node:fs').readFileSync('office-tests/v23/first/metrics.json','utf8'));
    await page.locator('#kind').selectOption('real');
    const counts=scores.public.v23.same;
    for(const [id,n] of Object.entries({changed:counts.value_changes,spoil:counts.spoiled,repair:counts.fixed,miss:counts.errors})){
      await page.locator('#filter').selectOption(id);
      if(await page.locator('#pager').innerText()!==(n?'1':'0')+' / '+n)throw Error('count '+id);
    }
    await page.locator('#filter').selectOption('all');
    await page.locator('#kind').selectOption('dense');
    await page.locator('#zoom').click();
    if(errors.length)throw Error(errors);
    console.log(run,before,total,'OK');
  } finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
