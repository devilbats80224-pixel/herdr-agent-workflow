import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import assert from "node:assert/strict";
import { phases, selectPhase } from "../herdr-mod/workflow.mjs";

const config={space:"s-demo",tab:"tab-demo",folder:"/tmp/demo",claudePane:"p1",codexPane:"p2"};
const spaces=[{id:"s-demo",machine:null,folder:"/tmp/demo",tabs:[{id:"tab-demo"}]}];
const panes=[
  {pane:"p0",tab:"elsewhere",terminal:"t0",cwd:"/tmp/demo",program:{key:"claude"}},
  {pane:"p1",tab:"tab-demo",terminal:"t1",cwd:"/tmp/demo",program:{key:"claude"}},
  {pane:"p2",tab:"tab-demo",terminal:"t2",cwd:"/tmp/demo",program:{key:"codex"}},
];
const call=(id,{binding=config, space=config.space,tab=config.tab,workspaces=spaces,views=panes}={},effects=[]) =>
  selectPhase(id,binding,space,tab,workspaces,views,text=>effects.push(["clipboard",text]),(...a)=>effects.push(a));

test("repeated clicks on all phases only copy and focus the fixed panes; never create a tab",()=>{
  const effects=[];
  for(let round=0;round<2;round++) for (const phase of phases) call(phase.id,{},effects);
  assert.equal(effects.length,16);
  assert.deepEqual(effects.filter((_,i)=>i%2),[
    ["pane.focus",{pane:"p1"}],["pane.focus",{pane:"p2"}],["pane.focus",{pane:"p1"}],["pane.focus",{pane:"p2"}],
    ["pane.focus",{pane:"p1"}],["pane.focus",{pane:"p2"}],["pane.focus",{pane:"p1"}],["pane.focus",{pane:"p2"}],
  ]);
  for(const [command,text] of effects.filter((_,i)=>!(i%2))) {
    assert.equal(command,"clipboard");
    assert.ok(text.includes("workflows/agent-workflow-demo/README.md"));
  }
});
test("fails without touching clipboard or focus for invalid, moved, nonterminal and shell targets",()=>{
  const effects=[];
  for(const [id, opts] of [
    ["shell",{}],["brief",{space:"wrong"}],["brief",{tab:"wrong"}],
    ["brief",{binding:{...config,claudePane:"p0"}}],["brief",{binding:{...config,claudePane:"p2"}}],
    ["brief",{workspaces:[{...spaces[0],machine:"ssh"}]}],
    ["spec",{views:[...panes.slice(0,2),{...panes[2],program:{key:"shell"}}]}],
    ["spec",{views:[...panes.slice(0,2),{...panes[2],terminal:null}]}],
    ["spec",{views:[...panes.slice(0,2),{...panes[2],cwd:"/tmp/wrong"}]}],
  ]) assert.throws(()=>call(id,opts,effects),/沒有複製/);
  assert.deepEqual(effects,[]);
});


test("grill-me batches independent questions without guessing dependencies",()=>{
  const brief=phases.find(p=>p.id==="brief");
  assert.ok(brief);
  assert.match(brief.task,/互不依賴/);
  assert.match(brief.task,/編號.*建議答案/);
  assert.match(brief.task,/等待使用者回覆/);
  assert.doesNotMatch(brief.task,/一次問使用者一題/);
});


test("the release-summary CLI emits both formats and enforces each evidence case",()=>{
  const root=fileURLToPath(new URL("..",import.meta.url));
  const result=spawnSync("python3",["-B","-m","unittest","discover","-s","tests","-p","test_release_summary.py","-v"],{
    cwd:root,encoding:"utf8",timeout:30000
  });
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr || result.stdout);
  assert.match(result.stderr,/Ran (?:1[5-9]|[2-9][0-9]+) tests/, "Python CLI/evidence cases did not actually run");
});

test("offline release HTML renders without overflow in real Chrome on mobile and desktop", () => {
  const result=spawnSync(process.execPath, [fileURLToPath(new URL("verify-release-browser.mjs",import.meta.url))],
    {encoding:"utf8",timeout:90000});
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr || result.stdout);
  const report=JSON.parse(result.stdout);
  assert.equal(report.receipt.length,8);
  assert.equal(report.external_requests,0);
});

test("interactive workbench imports unseen files, recalculates, preserves drafts and exports real changes", () => {
  const result=spawnSync(process.execPath,[fileURLToPath(new URL("verify-workbench-browser.mjs",import.meta.url))],{
    encoding:"utf8",timeout:90000
  });
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr||result.stdout);
  const report=JSON.parse(result.stdout);
  assert.equal(report.states.length,8);
  assert.deepEqual(report.widths,[320,390,430,1365]);
  assert.equal(report.exports,4);
  assert.equal(report.external_requests,0);
});
