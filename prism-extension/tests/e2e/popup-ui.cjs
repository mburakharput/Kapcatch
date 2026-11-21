// Real built React UI, mocked browser/native responses. This is not native e2e.
const {chromium}=require('@playwright/test');
const path=require('path');const fs=require('fs');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
 const context=await browser.newContext({viewport:{width:460,height:700}});
 const dist=path.resolve(__dirname,'../../dist');
 await context.route('https://kapcatch.test/**',route=>{
  const name=new URL(route.request().url()).pathname;
  const file=path.resolve(dist,'.'+name);
  if(!file.startsWith(dist+path.sep))return route.abort();
  const ext=path.extname(file);return route.fulfill({path:file,contentType:ext==='.js'?'text/javascript':ext==='.css'?'text/css':ext==='.html'?'text/html':'image/png'});
 });
 await context.addInitScript(()=>{
  const item={id:'fixture',url:'https://x.com/u/status/123',type:'video',source:'connector',filename:'Fixture.mp4',mimeType:'',pageUrl:'https://x.com/u/status/123',pageTitle:'Fixture',detectedAt:1,downloadable:false};
  window.chrome={tabs:{query:(_,cb)=>cb([{id:1,url:item.pageUrl,title:'Fixture'}])},runtime:{
   lastError:undefined,onMessage:{addListener(){},removeListener(){}},
   sendMessage(message,cb){
    const requests=JSON.parse(localStorage.requests||'[]');requests.push(message);localStorage.requests=JSON.stringify(requests);
    let reply={};
    switch(message.type){
     case 'GET_SETTINGS':reply={settings:{theme:'light',folderMode:'ask'}};break;
     case 'GET_DOWNLOADS':reply={downloads:JSON.parse(localStorage.downloads||'[]'),history:[],motorHealth:{isConnected:true}};break;
     case 'SCAN_PAGE':reply={items:[item]};break;
     case 'GET_MEDIA_FORMATS':reply={formats:[{height:720},{height:1080}]};break;
     case 'PICK_FOLDER':case 'VALIDATE_FOLDER':reply={path:'C:\\Fixture'};break;
     case 'START_DOWNLOAD':reply={task:{id:'task_fixture',mediaId:'fixture',url:item.url,filename:'Fixture.mp4',status:'in_progress',motorTaskId:'motor_fixture',startedAt:1,bytesReceived:0,totalBytes:-1,phase:'video',progressPercent:25,speed:'1 MiB/s',eta:'00:03'}};localStorage.downloads=JSON.stringify([reply.task]);break;
    }
    if(cb){queueMicrotask(()=>cb(reply));return;}return Promise.resolve(reply);
   }
  }};
 });
 const page=await context.newPage();const url='https://kapcatch.test/src/popup/index.html';
 await page.goto(url);await page.getByRole('button',{name:'İndir',exact:true}).first().click();
 await page.getByRole('dialog').waitFor();
 await page.getByRole('dialog').locator('select').first().selectOption('720');
 await page.getByRole('button',{name:'Klasör seç…'}).click();
 await page.waitForTimeout(100);
 let starts=await page.evaluate(()=>JSON.parse(localStorage.requests).filter(r=>r.type==='START_DOWNLOAD'));
 if(starts.length)throw new Error('UI started a task before explicit confirmation');
 await page.screenshot({path:path.resolve(__dirname,'../../../reports/popup-options.png')});
 await page.getByRole('button',{name:'MP4 olarak indir'}).click();
 await page.getByText('Fixture.mp4',{exact:true}).waitFor();
 starts=await page.evaluate(()=>JSON.parse(localStorage.requests).filter(r=>r.type==='START_DOWNLOAD'));
 if(starts.length!==1||!starts[0].payload.userConfirmed||starts[0].payload.maxHeight!==720||starts[0].payload.outputDir!=='C:\\Fixture')throw new Error('Explicit request payload incorrect');
 await page.close();const reopened=await context.newPage();await reopened.goto(url);
 await reopened.getByRole('tab',{name:/İndirmeler/}).click();
 await reopened.getByText('Fixture.mp4',{exact:true}).waitFor();
 await reopened.screenshot({path:path.resolve(__dirname,'../../../reports/popup-reopened.png')});
 fs.writeFileSync(path.resolve(__dirname,'../../../reports/popup-ui.json'),JSON.stringify({status:'passed',scope:'built UI with mocked browser/native responses',checks:['no task before explicit click','folder payload','explicit confirmation','reopened task view'],actualMediaDownloaded:false},null,2));
 console.log('PASS: built popup UI; native/browser responses mocked');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

