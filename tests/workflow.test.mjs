import { test } from "node:test";
import assert from "node:assert/strict";
import { phases, launchOptions } from "../herdr-mod/workflow.mjs";

const context={space:"s-demo",folder:"/tmp/demo"};
test("four click actions bind the same explicit workspace and folder",()=>{
  assert.deepEqual(phases.map(p=>p.id),["brief","spec","build","review"]);
  for (const p of phases) {
    const actual=launchOptions(p.id,context);
    assert.equal(actual.space,context.space);
    assert.equal(actual.folder,context.folder);
    assert.equal(actual.focus,true);
    assert.ok(actual.task.includes("workflows/agent-workflow-demo/README.md"));
  }
});
test("only Claude and Codex argv; both Codex tasks explicitly read only",()=>{
  for(const p of phases) {
    const expected=p.role.startsWith("Claude")
      ?["claude"]:["codex","--sandbox","read-only","--ask-for-approval","never"];
    assert.deepEqual(launchOptions(p.id,context).argv,expected);
  }
});
test("bad action or absent scope never launches a command",()=>{
  assert.throws(()=>launchOptions("shell",context),/沒送出/);
  for(const bad of [{space:"",folder:"/tmp/demo"},{space:"s-demo",folder:"relative"},{space:"s-demo",folder:"/tmp/foo\nbar"}]){
    assert.throws(()=>launchOptions("brief",bad),/沒送出/);
  }
});
