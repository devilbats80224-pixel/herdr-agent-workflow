import {test, expect} from '@playwright/test';
import {fileURLToPath} from 'node:url';

const pdf = fileURLToPath(new URL('../../demo/docs/PDF-200.pdf', import.meta.url));
const input = page => page.getByRole('textbox',{name:'查詢關鍵字'});
const submit = page => page.getByRole('button',{name:'查詢',exact:true});
const citation = page => page.getByRole('list',{name:'引用來源'}).getByRole('listitem');
const status = (page,name) => page.getByRole('region',{name}).getByRole('status');
const searchStatus = page => status(page,'2. 查詢文件');
async function open(page) {
  await page.goto('/typed-workbench');
  await expect(page.getByRole('heading',{name:'上傳文件，查到原文'})).toBeVisible();
}
async function uploadAndFind(page) {
  await page.getByLabel('選擇文件').setInputFiles(pdf);
  await page.getByRole('button',{name:'上傳與建立索引'}).click();
  await expect(status(page,'1. 上傳文件')).toContainText('已建立索引：PDF-200.pdf');
  await input(page).fill('PDF-200 ALARM-931');
  await submit(page).click();
  await expect(searchStatus(page)).toHaveText('找到可引用片段');
  await expect(citation(page).first()).toContainText('PDF-200.pdf · 第 2 頁');
  await expect(citation(page).first()).toContainText('ALARM-931');
}
test('same uploaded PDF, citation and no-result behavior as existing page',async ({page},info)=>{
  await open(page);
  await uploadAndFind(page);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('DOM.enable');
  await cdp.send('CSS.enable');
  const {root} = await cdp.send('DOM.getDocument');
  const {nodeId} = await cdp.send('DOM.querySelector',{nodeId:root.nodeId,selector:'main h1'});
  const {fonts} = await cdp.send('CSS.getPlatformFontsForNode',{nodeId});
  expect(fonts.some(font=>font.glyphCount>0&&/Noto Sans CJK TC|Noto Sans TC|PingFang TC|Heiti TC/i.test(font.familyName+' '+font.postScriptName))).toBe(true);
  await info.attach('rendered-cjk-fonts',{body:JSON.stringify(fonts),contentType:'application/json'});
  await cdp.detach();
  await page.screenshot({path:info.outputPath('typed-pdf-page-2.png'),fullPage:true});
  await page.getByRole('link',{name:'返回原版文件查詢'}).click();
  await page.locator('#query').fill('PDF-200 ALARM-931');
  await page.locator('#knowledge-search').getByRole('button').click();
  const source=page.locator('#document-sources .source-ref').filter({hasText:'PDF-200.pdf'}).first();
  await expect(source).toContainText('第 2 頁');
  await page.locator('#query').fill('NOT-IN-SOURCE-8874');
  await page.locator('#knowledge-search').getByRole('button').click();
  await expect(page.locator('#document-sources .source-ref')).toHaveCount(0);
  await expect(page.locator('#search-results h2').first()).toHaveText('查無可引用資料');
  await open(page);
  await input(page).fill('NOT-IN-SOURCE-8874');
  await submit(page).click();
  await expect(searchStatus(page)).toHaveText('查無可引用資料');
  await expect(citation(page)).toHaveCount(0);
});
test('no file, unsupported file and blank query do not produce a citation', async ({page})=>{
  await open(page);
  await page.getByRole('button',{name:'上傳與建立索引'}).click();
  await expect(status(page,'1. 上傳文件')).toHaveText('請選擇非空白文件。');
  await page.getByLabel('選擇文件').setInputFiles({name:'synthetic.bin',mimeType:'application/octet-stream',buffer:Buffer.from('SYNTH-EVIDENCE-1')});
  await page.getByRole('button',{name:'上傳與建立索引'}).click();
  await expect(status(page,'1. 上傳文件')).toHaveText('不支援此文件格式。');
  await input(page).fill('   ');
  await submit(page).click();
  await expect(searchStatus(page)).toHaveText('請輸入 1 到 250 個字。');
  await expect(citation(page)).toHaveCount(0);
});
test('network error and invalid API shape discard results; retry recovers', async ({page})=>{
  await open(page);
  await uploadAndFind(page);
  const url='**/typed-workbench/search?*';
  await page.route(url,route=>route.abort('failed'));
  await submit(page).click();
  await expect(searchStatus(page)).toContainText('查詢失敗');
  await expect(citation(page)).toHaveCount(0);
  await expect(submit(page)).toBeEnabled();
  await page.unroute(url);
  await page.route(url,route=>route.fulfill({json:{hits:[{source:'bogus.pdf',page:'2',start_line:1,end_line:2,quote:'stale'}]}}));
  await submit(page).click();
  await expect(searchStatus(page)).toContainText('查詢失敗');
  await expect(citation(page)).toHaveCount(0);
  await page.unroute(url);
  await submit(page).click();
  await expect(citation(page).first()).toContainText('第 2 頁');
});
for (const width of [320,390,430]) {
  test(`cited result and tap targets fit at ${width}px`,async ({browser},info)=>{
    const context=await browser.newContext({viewport:{width,height:850},isMobile:true,hasTouch:true,deviceScaleFactor:1,baseURL:info.project.use.baseURL});
    try {
      const page=await context.newPage();
      await open(page);
      await uploadAndFind(page);
      expect(await page.evaluate(()=>[document.documentElement.clientWidth,document.documentElement.scrollWidth])).toEqual([width,width]);
      for (const button of await page.getByRole('button').all()) expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44);
      await page.screenshot({path:info.outputPath(`typed-${width}.png`),fullPage:true});
    } finally { await context.close(); }
  });
}

test('citation text with angle brackets is rendered literally', async ({page})=>{
  await open(page);
  const text='TAG-DEMO-123 literal <em>source</em> end.';
  await page.getByLabel('選擇文件').setInputFiles({name:'tags.txt',mimeType:'text/plain',buffer:Buffer.from(text)});
  await page.getByRole('button',{name:'上傳與建立索引'}).click();
  await expect(status(page,'1. 上傳文件')).toContainText('已建立索引：tags.txt');
  await input(page).fill('TAG-DEMO-123');
  await submit(page).click();
  await expect(citation(page).first()).toContainText(text);
  await expect(citation(page).locator('em')).toHaveCount(0);
});

test('slow search does not let an edited query acquire old citations', async ({page})=>{
  await open(page);
  await uploadAndFind(page);
  const url='**/typed-workbench/search?*';
  let signalRequest;
  const requestStarted=new Promise(resolve=>{signalRequest=resolve});
  let release;
  const waitForRelease=new Promise(resolve=>{release=resolve});
  await page.route(url,async route=>{
    signalRequest();
    await waitForRelease;
    await route.continue();
  });
  await submit(page).click();
  await requestStarted;
  try {
    await expect(input(page)).toBeDisabled({timeout:1000});
    await expect(citation(page)).toHaveCount(0);
  } finally {
    release();
    await page.unrouteAll({behavior:'wait'});
  }
  await expect(citation(page).first()).toContainText('第 2 頁');
  await input(page).fill('NOT-IN-SOURCE-8874');
  await expect(citation(page)).toHaveCount(0);
});
