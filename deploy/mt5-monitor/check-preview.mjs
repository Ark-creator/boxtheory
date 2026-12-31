import { spawn } from 'node:child_process';
import { readFileSync,writeFileSync,mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import assert from 'node:assert/strict';
import {exampleSnapshot} from './server.test.mjs';

const profile=mkdtempSync(join(tmpdir(),'MonitorPreviewTest-'));
const root=import.meta.dirname;
const browser=spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
 ['--headless=new','--hide-scrollbars','--disable-background-networking','--disable-component-update',
  '--disable-extensions','--no-first-run','--disable-default-apps','--disable-sync',
  '--user-data-dir='+profile,'--remote-debugging-pipe','about:blank'],
 {windowsHide:true,stdio:['ignore','ignore','pipe','pipe','pipe']});
const req=new Map();
const timeout=setTimeout(()=>{throw Error('Test timeout');},30000);
let id=0, partial='',sessionId;
browser.stdio[4].setEncoding('utf8');
browser.stdio[4].on('data',s=>{
 const parts=(partial+s).split('\0');
 partial=parts.pop();
 for(const r of parts){
  const e=JSON.parse(r);
  const action=req.get(e.id);
  if(action){req.delete(e.id);if(e.error)action.reject(Error(JSON.stringify(e.error)));else action.resolve(e.result);}
 }
});
function send(method,params={}){
 return new Promise((resolve,reject)=>{
   req.set(++id,{resolve,reject});
   browser.stdio[3].write(JSON.stringify({method,params,id,sessionId})+'\0');
 });
}
const read=p=>readFileSync(join(root,p),'utf8');
async function run(expression) {
 const reply=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
 if(reply.exceptionDetails)throw Error(reply.exceptionDetails.exception.description);
 return reply.result.value;
}
async function page(html){
 await send('Page.navigate',{url:'about:blank'});
 const {frameTree:{frame}}=await send('Page.getFrameTree');
 await send('Page.setDocumentContent',{frameId:frame.id,html});
 await run('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(1))))');
}
async function viewport(width,height){
 await send('Emulation.setDeviceMetricsOverride',{width,height,mobile:width<600,deviceScaleFactor:1});
}
try{
 const {targetId}=await send('Target.createTarget',{url:'about:blank'});
 sessionId=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId;
 await send('Page.enable');
 for(const width of [1366,390,320]){
  await viewport(width,870);
  await page(read('preview.html'));
  assert.equal(await run('document.querySelector("#examples").length'),5);
  for(const i of [1,2,3,4,0]){
    await run('document.querySelector("#examples").value="'+i+'";document.querySelector("#examples").onchange()');
    assert.equal(await run('document.body.scrollWidth'),width);
    assert.equal(await run('document.querySelectorAll("#positions button").length'),[3,1,1,1,0][i]);
    for(const n of [90,30,60]){
      await run('document.querySelector("[data-n=\''+n+'\']").click()');
      assert.equal(await run('document.querySelectorAll("#chart rect").length'),n);
    }
  }
  await run('document.querySelectorAll("#positions button")[2].click()');
  assert(await run('document.querySelector("#chart").textContent.includes("4377.34")'));
  await run('document.querySelectorAll("#positions button")[0].click()');
  const height = await run('Math.ceil(document.querySelector("main").getBoundingClientRect().height)');
  if(width!==320){
    const {data}=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width,height,scale:1}});
    writeFileSync(join(root,width===390?'phone.png':'desktop.png'),Buffer.from(data,'base64'));
  }
  console.log(width,height,'all scenarios and candle selectors passed');
 }
 const fake=exampleSnapshot();
 const html=read('public/index.html').replace('<link rel="stylesheet" href="/style.css">','<style>'+read('public/style.css')+'</style>')
     .replace('<script src="/app.js"></script>', '<script>window.setInterval=(fn,ms)=>window["check"+ms]=fn; window.payload={snapshot:null,receivedAt:null,now:0,quoteChangedAt:null};window.fetch=async()=>({ok:true,json:async()=>payload});</script><script>'+read('public/app.js')+'</script>');
 await page(html);
 assert.match(await run('document.getElementById("state").textContent'),/Waiting/);
 for(const [age,quote,kind] of [[2,2,'ok'],[50,2,'error'],[2,60,'waiting']]){
  const payload={snapshot:fake,receivedAt:fake.capturedAt,now:fake.capturedAt+age,quoteChangedAt:fake.capturedAt+age-quote};
  await run('window.payload='+JSON.stringify(payload)+';window.check5000()');
  assert.equal(await run('document.querySelector("#notice").dataset.state'),kind);
 }
 await run('window.fetch=async()=>{throw Error("offline")};window.check5000()');
 assert.match(await run('document.querySelector("#state").textContent'),/disconnected/);
 console.log('Waiting, fresh, stale, unchanged and disconnected states passed');
} finally {
 clearTimeout(timeout);
 browser.stdio[3].write(JSON.stringify({method:'Browser.close',id:++id})+'\0');
 browser.stdio[3].end();
}
