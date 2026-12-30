const { chromium }=require('playwright'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.SCOUT_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking','--disable-extensions']});
 try{
  const p=await browser.newPage({viewport:{width:1360,height:940},offline:true}), errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.resolve('office-tests/v24/review.html')).href);
  const sel=(i,x)=>p.selectOption('#'+i,x);
  const n=()=>p.locator('#case option').count();
  const img=()=>p.waitForFunction(()=>document.getElementById('screen').width>300&&document.getElementById('zoom').height>2,null,{timeout:10000});
  await img();
  assert.equal(await n(),52);
  await sel('win','10');assert.equal(await n(),5);
  await sel('win','');await sel('arm','E');await sel('right','initial');await sel('change','01');
  assert.equal(await n(),4);
  await sel('change','10');assert.equal(await n(),1);
  await img();assert.match(await p.locator('#task').innerText(),/PyCharm/i);
  await p.screenshot({path:'eval-v24/review-qa.png'});
  await sel('change','');await sel('lang','cn');assert.equal(await n(),26);
  await sel('category','Office');assert((await n())>0);
  await sel('category','全部');await sel('lang','');await sel('arm','A');
  for(const [ds,num] of [['v2',12],['venus',24],['full',3162]]){
   if(await p.locator('#ds option[value="'+ds+'"]').count()){
     await sel('ds',ds);assert.equal(await n(),num);await img()
   }
  }
  assert.deepEqual(errors,[]);console.log('OK offline browser, counts, filters, image canvas, initial comparison, no page errors')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
