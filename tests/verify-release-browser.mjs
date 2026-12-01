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
const draw = (input, out) => {
  const run=spawnSync('python3',[join(app,'release_summary.py'),input,'--out-dir',out],
    {encoding:'utf8',timeout:15000});
  assert.ifError(run.error);
  assert.equal(run.status,0,run.stderr);
  return pathToFileURL(join(out,'release-summary.html')).href;
};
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
  const src = join(app, 'examples','release-demo.json');
  const base = draw(src,join(scratch,'base'));
  const long = JSON.parse(readFileSync(src, 'utf8'));
  long.version += 'longVersionIdentifier'.repeat(30);
  long.changes.push('unbrokenChange'.repeat(30));
  long.tests[0].name='unbrokenTestName'.repeat(30);
  long.tests[0].evidence='LONGEVIDENCE'.repeat(30);
  const longInput=join(scratch,'long.json');
  writeFileSync(longInput,JSON.stringify(long));
  const stress=draw(longInput,join(scratch,'stress'));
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
  const receipt=[];
  for (const [scenario,url] of [['normal',base],['long-text',stress]]) {
    for (const width of [320,390,430,1365]) {
      await cdp('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:width<600});
      await cdp('Page.navigate',{url});
      await until(()=>js('document.readyState === "complete" && location.href === '+JSON.stringify(url)),'release artifact render');
      const state=await js(`(()=>{
        const root=document.documentElement, text=document.body.innerText;
        const groups=['通過','失敗','未驗證','待釐清'];
        const headings=['版本','變更','測試','風險','下一步'];
        const missing=[...groups,...headings,'1.4.0-rc.2','DEMO-020','DEMO-021'].filter(x=>!text.includes(x));
        return {windowWidth:innerWidth,viewport:root.clientWidth,scroll:Math.max(root.scrollWidth,document.body.scrollWidth),
                missing, hasLang:['zh-hant','zh-tw','zh-hant-tw'].includes(root.lang.toLowerCase())};
      })()`);
      assert.equal(state.windowWidth,width,`${scenario}: layout width changed (check mobile viewport or overflow)`);
      if (width<600) assert.equal(state.viewport,width,`${scenario}: mobile viewport metadata missing at ${width}px`);
      assert.equal(state.scroll,state.viewport,`${scenario}: horizontal overflow at ${width}px (${state.scroll}px)`);
      assert.deepEqual(state.missing,[],`${scenario} status, sections or evidence not visible at ${width}px`);
      assert(state.hasLang,'HTML must declare Traditional Chinese');
      receipt.push({scenario,width,result:'PASS'});
      if (process.env.RELEASE_BROWSER_EVIDENCE) {
        mkdirSync(process.env.RELEASE_BROWSER_EVIDENCE,{recursive:true});
        const frame=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
        writeFileSync(join(process.env.RELEASE_BROWSER_EVIDENCE,`${scenario}-${width}.png`),Buffer.from(frame.data,'base64'));
      }
    }
  }
  assert.deepEqual(remote,[],'Offline deliverable tried to access external assets');
  console.log(JSON.stringify({receipt,external_requests:remote.length}));
} finally {
  if(socket)socket.close();
  if(browser && browser.exitCode===null && browser.signalCode===null) {
    browser.kill();
    for(let i=0;i<30 && browser.exitCode===null && browser.signalCode===null;i++) await sleep(50);
    if(browser.exitCode===null && browser.signalCode===null)browser.kill('SIGKILL');
  }
  rmSync(scratch,{recursive:true,force:true,maxRetries:2,retryDelay:100});
}
