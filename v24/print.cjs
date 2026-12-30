const {chromium}=require('playwright'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.SCOUT_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--disable-gpu','--disable-background-networking','--disable-extensions']});
 try{
  const page=await browser.newPage({offline:true});
  const base=path.resolve('office-tests/v24/v24-evaluation');
  await page.emulateMedia({media:'print'});
  await page.goto(pathToFileURL(base+'.html').href);
  const faults=await page.evaluate(async()=>{
    await document.fonts.ready;
    return [...document.querySelectorAll('section')].map((s,i)=>[i+1,s.querySelector('main').getBoundingClientRect().bottom-s.querySelector('footer').getBoundingClientRect().top,s.scrollWidth-s.clientWidth]).filter(q=>q[1]>-5||q[2]>1)
  });
  if(faults.length)throw Error('page bounds '+JSON.stringify(faults));
  await page.pdf({path:base+'.pdf',printBackground:true,preferCSSPageSize:true});
  console.log('pages',await page.locator('section').count(),'no overflow')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
