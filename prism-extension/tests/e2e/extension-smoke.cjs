// Real extension in isolated Chrome/Edge profiles; no media downloads.
const {chromium}=require('@playwright/test');
const path=require('path');
const fs=require('fs');
(async()=>{
 const results=[];
 for(const channel of ['chrome','msedge']){
  let context;
  try{
   const extension=path.resolve(__dirname,'../../dist');
   const profile=path.resolve(__dirname,`../../../../../work/browser-${channel}-${Date.now()}`);
   context=await chromium.launchPersistentContext(profile,{channel,headless:true,ignoreDefaultArgs:['--disable-extensions'],
    args:[`--disable-extensions-except=${extension}`,`--load-extension=${extension}`]});
   const worker=context.serviceWorkers()[0]||await context.waitForEvent('serviceworker',{timeout:10000});
   const id=new URL(worker.url()).host;
   await context.route('https://x.com/**',route=>route.fulfill({contentType:'text/html',body:'<title>Kapcatch fixture</title><body>Video page fixture</body>'}));
   const page=await context.newPage();await page.goto('https://x.com/test/status/123456789');
   await page.waitForTimeout(1000);
   const detected=await worker.evaluate(async()=>{
    const tabs=await chrome.tabs.query({});const tab=tabs.find(t=>t.url?.includes('/status/123456789'));
    return chrome.tabs.sendMessage(tab.id,{type:'SCAN_PAGE'});
   });
   if(!detected.items?.some(i=>i.type==='video'&&i.pageUrl.includes('/status/123456789')))throw new Error('X page not listed: '+JSON.stringify(detected));
   const stored=await worker.evaluate(()=>chrome.storage.local.get(null));
   if((stored.downloads||[]).length)throw new Error('Unexpected automatic task');
   const ui=await context.newPage();await ui.goto(`chrome-extension://${id}/src/popup/index.html`);
   await ui.screenshot({path:path.resolve(__dirname,`../../../test-${channel}.png`)});
   results.push({channel,status:'passed',checks:['actual extension loaded','X page detection from actual content script','no automatic tasks','UI rendered'],limitations:['native host integration and actual popup interaction not tested']});
  }catch(e){results.push({channel,status:'blocked_or_failed',error:String(e)});}
  finally{if(context)await context.close();}
 }
 fs.writeFileSync(path.resolve(__dirname,'../../../test-browser.json'),JSON.stringify(results,null,2));
 console.log(JSON.stringify(results,null,2));
 if(results.some(r=>r.status!=='passed'))process.exitCode=1;
})();
