// Isolated real-Chrome regression. Reuses the document Demo's viewport/overflow procedure.
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { accessSync, mkdtempSync, readFileSync, rmSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { setTimeout as sleep } from 'node:timers/promises';

const repo = fileURLToPath(new URL('..', import.meta.url));
const app = join(repo,'workflows','agent-workflow-demo');
const chrome = [process.env.CHROME_BIN, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome', '/usr/bin/chromium'].filter(Boolean).find(p => { try { accessSync(p); return true; } catch { return false; } });
assert(chrome && typeof WebSocket === 'function', 'Real Chrome and Node 22+ are required for mobile regression');
const scratch = mkdtempSync(join(tmpdir(),'release-browser-'));
let browser, socket, browserError;
let chromeStderr='';
const chromeDiagnostic=()=>chromeStderr.trim().split('\n').slice(-6).join('\n');
async function until(check, label, timeoutMs=10000) {
  const deadline=performance.now()+timeoutMs;
  let last;
  while (performance.now()<deadline) {
    if (browserError) throw new Error(`Chrome launch failed: ${browserError.message}`);
    if (browser && (browser.exitCode!==null || browser.signalCode!==null))
      throw new Error(`Chrome exited during ${label} (exit=${browser.exitCode}, signal=${browser.signalCode})\n${chromeDiagnostic()}`);
    try {const result=await check(); if(result)return result;} catch (e) {last=e;}
    await sleep(100);
  }
  throw new Error(`Timed out: ${label} after ${timeoutMs} ms; last observed: ${last?.code || last?.name || 'no result'}\n${chromeDiagnostic()}`);
}
try {
  const url=pathToFileURL(join(app,'workbench.html')).href;
  const input=join(scratch,'NEW-CUSTOMER.json'), second=join(scratch,'second.csv'), broken=join(scratch,'invalid.json');
  writeFileSync(input,JSON.stringify({version:'9.7.4-UNSEEN',tests:[{name:'alpha',status:'pass',evidence:'QA-77'},{name:'beta',status:'fail',evidence:'QA-88'},{name:'gamma',status:'pass',evidence:''}]}));
  writeFileSync(second,'version,name,status,evidence\n2.11,"mobile, tap",pass,"X,27"\n2.11,desktop,fail,F28\n');
  writeFileSync(broken,'not-json');
  const badCsv=join(scratch,'bad-width.csv'), multi=join(scratch,'multiline.csv');
  writeFileSync(badCsv,'version,name,status,evidence\n,\n');
  writeFileSync(multi,'version,name,status,evidence\n2.12,Multiline,pass,"QA-ONE\nQA-TWO"\n');
  browser=spawn(chrome,['--headless','--disable-background-networking','--no-first-run',
    '--no-default-browser-check','--disable-extensions','--no-proxy-server','--disable-dev-shm-usage',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
    '--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
    '--user-data-dir='+join(scratch,'profile'),'about:blank'],{stdio:['ignore','ignore','pipe']});
  browser.once('error', error=>{browserError=error;});
  browser.stderr.setEncoding('utf8').on('data', chunk=>{chromeStderr=(chromeStderr+chunk).slice(-8192);});
  const port=await until(()=>{
    const fromStderr=/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//.exec(chromeStderr)?.[1];
    return fromStderr || readFileSync(join(scratch,'profile','DevToolsActivePort'),'utf8').split('\n')[0];
  },'Chrome listener',30000);
  const target=await until(async ()=>(await (await fetch('http://127.0.0.1:'+port+'/json/list')).json())
    .find(x=>x.type==='page'),'Chrome page');
  socket=new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error('Cannot attach Chrome debugger')),5000);
    socket.addEventListener('open',()=>{clearTimeout(timer);resolve();},{once:true});
    socket.addEventListener('error',()=>{clearTimeout(timer);reject(new Error('Chrome socket error'));},{once:true});
  });
  let seq=0;
  const inflight=new Map(), remote=[];
  socket.addEventListener('message',({data})=>{
    const m=JSON.parse(data);
    if (m.method==='Network.requestWillBeSent' && /^https?:/.test(m.params.request.url)) remote.push(m.params.request.url);
    const slot=inflight.get(m.id); if (!slot)return;
    inflight.delete(m.id); clearTimeout(slot.timer);
    if(m.error)slot.reject(new Error(m.error.message)); else slot.resolve(m.result);
  });
  const cdp=(method,params={})=>new Promise((resolve,reject)=>{
    const id=++seq;
    const timer=setTimeout(()=>{inflight.delete(id);reject(new Error('Timeout: '+method));},10000);
    inflight.set(id,{resolve,reject,timer});
    socket.send(JSON.stringify({id,method,params}));
  });
  const js=async expression=>(await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true})).result.value;
  await cdp('Network.enable');
  await cdp('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await cdp('Page.enable');
  await cdp('DOM.enable');await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:scratch});
  await cdp('Emulation.setDeviceMetricsOverride',{width:390,height:850,deviceScaleFactor:1,mobile:true});
  await cdp('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:1});
  await cdp('Page.navigate',{url});
  await until(()=>js('document.readyState==="complete" && !!document.querySelector("#metrics strong")'),'workbench ready');
  const metrics=()=>js("[...document.querySelectorAll('.metric strong')].map(x=>x.textContent)");
  const records=[];
  const check=async(v,n)=>{assert.deepEqual(await metrics(),v.map(String),n);records.push(n);};
  const jsel=selector=>'document.querySelector('+JSON.stringify(selector)+')';
  async function upload(file){
    const {root}=await cdp('DOM.getDocument'),{nodeId}=await cdp('DOM.querySelector',{nodeId:root.nodeId,selector:'#source'});
    await cdp('DOM.setFileInputFiles',{files:[file],nodeId});
    await until(()=>js(jsel('#source')+'.value===""'),'import completed');
  }
  async function touch(selector){
    const pos=await js('(()=>{const e='+jsel(selector)+';e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,h:r.height};})()');
    assert(pos.h>=44,selector+' below 44px');
    await cdp('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:pos.x,y:pos.y}]});
    await cdp('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  }
  async function edit(selector,v){
    await js('(()=>{const e='+jsel(selector)+';e.value='+JSON.stringify(v)+';e.dispatchEvent(new Event("input",{bubbles:true}));})()');
  }
  await check([0,0,0,0,'—'],'empty draft');
  await upload(input);
  await until(()=>js(jsel('#version')+'.value==="9.7.4-UNSEEN"'),'custom JSON loaded');
  await check([1,1,1,0,'50.0%'],'unseen JSON calculates original rate');
  await edit('.case:nth-child(3) [data-field=evidence]','CASE-NEW');
  await check([2,1,0,0,'66.7%'],'real edit recalculates');
  await edit('.case:nth-child(2) [data-field=name]','alpha');
  await check([1,0,0,2,'100.0%'],'exact conflict excluded from rate');
  await upload(broken);
  await until(()=>js(jsel('#notice')+'.textContent.includes("原本草稿保留")'),'invalid import');
  await check([1,0,0,2,'100.0%'],'bad import preserves draft');
  await upload(badCsv);
  assert((await js(jsel('#notice')+'.textContent')).includes('原本草稿保留'),'CSV wrong-width empty row cleared the draft');
  assert.equal(await js(jsel('#version')+'.value'),'9.7.4-UNSEEN');
  assert.equal(await js(jsel('.case:nth-child(3) [data-field=evidence]')+'.value'),'CASE-NEW');
  await touch('#add');await until(()=>js('document.querySelectorAll(".case").length===4'),'mobile add');
  await check([1,0,1,2,'100.0%'],'blank row is unverified');
  await edit('.case:nth-child(4) [data-field=name]','ERASED-ONLY');
  await touch('.case:nth-child(4) .withdraw');await until(()=>js('document.querySelectorAll(".case").length===3'),'mobile delete');
  await check([1,0,0,2,'100.0%'],'mobile deletion recalculates');
  for(const format of ['md','html']){
    await touch('#export-'+format);
    const result=await until(()=>readFileSync(join(scratch,'release-summary.'+format),'utf8'),'real download '+format);
    for(const t of ['9.7.4-UNSEEN','CASE-NEW','QA-77','QA-88','待釐清','100.0%'])assert(result.includes(t),'export missing '+t);
    assert(!result.includes('DEMO-2.0'),'fixed sample leaked to live export');
    assert(!result.includes('ERASED-ONLY'),'deleted row leaked to live export');
  }
  await upload(second);
  await until(()=>js(jsel('#version')+'.value==="2.11"'),'different CSV loaded');
  await check([1,1,0,0,'50.0%'],'new quoted CSV uses its own data');
  assert.equal(await js(jsel('[data-field=name]')+'.value'),'mobile, tap');
  assert.equal(await js(jsel('[data-field=evidence]')+'.value'),'X,27');
  await upload(multi);
  assert.equal(await js(jsel('[data-field=evidence]')+'.value'),'QA-ONE\nQA-TWO');
  await edit('[data-field=evidence]','\nQA-ONE\nQA-THREE\n');
  for(const format of ['md','html']){
    rmSync(join(scratch,'release-summary.'+format));
    await touch('#export-'+format);
    const output=await until(()=>readFileSync(join(scratch,'release-summary.'+format),'utf8'),'updated multiline download '+format);
    assert(output.includes(format==='md'?'證據：<br>QA-ONE<br>QA-THREE<br>':'證據：\nQA-ONE\nQA-THREE\n'),'multiline evidence lost in '+format);
    assert(!output.includes('QA-TWO'),'previous evidence leaked in '+format);
  }
  for(const width of [320,390,430,1365]){
    await cdp('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:width<600});
    const dims=await js('({w:innerWidth,c:document.documentElement.clientWidth,s:document.documentElement.scrollWidth})');
    assert.equal(dims.w,width);assert.equal(dims.c,dims.s,'horizontal overflow at '+width);
    if(process.env.RELEASE_BROWSER_EVIDENCE){
      mkdirSync(process.env.RELEASE_BROWSER_EVIDENCE,{recursive:true});await js('scrollTo(0,0)');
      const image=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
      writeFileSync(join(process.env.RELEASE_BROWSER_EVIDENCE,'workbench-'+width+'.png'),Buffer.from(image.data,'base64'));
    }
  }
  assert.deepEqual(remote,[],'workbench must not use external services');
  console.log(JSON.stringify({states:records,exports:4,widths:[320,390,430,1365],external_requests:remote.length}));
} finally {
  if(socket)socket.close();
  if(browser && browser.exitCode===null && browser.signalCode===null) {
    browser.kill();
    for(let i=0;i<30 && browser.exitCode===null && browser.signalCode===null;i++) await sleep(50);
    if(browser.exitCode===null && browser.signalCode===null)browser.kill('SIGKILL');
  }
  rmSync(scratch,{recursive:true,force:true,maxRetries:2,retryDelay:100});
}
