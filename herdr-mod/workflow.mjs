export const phases = [
  {
    id:"brief", step:"01", title:"釐清需求", role:"Claude · grill-me",
    detail:"把互不依賴的問題分批問，附建議答案；依賴上一輪的留到下一輪。",
    agent:"claude", task:"在本專案找 grill-me，依它的訪談方式分輪。每輪把能同時決定且互不依賴的問題編號列在同一份訊息，附簡短的建議答案。題目、規格或文件能回答的不用再問；要等本輪答案才能判斷的留到下一輪。先由總控在原聊天一次轉達該輪，再等待使用者回覆。先看 workflows/agent-workflow-demo/README.md。只讀需求與簡報範本；本階段請勿修改檔案或實作。問題確認後提供可讓人審閱的簡報草稿。"
  },
  {
    id:"spec", step:"02", title:"規格與決策", role:"Codex · OpenSpec · ADR",
    detail:"根據已核定簡報擬規格，說明選項、取捨與驗收案例。",
    agent:"codex", task:"先讀 workflows/agent-workflow-demo/README.md 與其中的簡報範本，再讀現有 OpenSpec 狀態。只讀。在對話提出待確認的 OpenSpec 規格和 ADR 草案；列出選項、風險及如何驗收，不自行假設是否已有核准。"
  },
  {
    id:"build", step:"03", title:"原型與測試", role:"Claude · OpenSpec · pstack",
    detail:"只做已核定的範圍，先有驗收案例，再讓原型通過。",
    agent:"claude", task:"讀 workflows/agent-workflow-demo/README.md。先核對本對話使用者明確核定的規格與驗收範圍；未核定就停在請求確認。只修改本練習專案的 workflows/agent-workflow-demo/ 下的原型或測試，不碰設定、GitHub、其他專案和網路服務。參考 pstack 的證據導向原則，報測試的真實結果與未驗項。"
  },
  {
    id:"review", step:"04", title:"反向檢查", role:"Codex · 獨立審查",
    detail:"查實作與規格的差異；不代改，不把沒跑的測試當通過。",
    agent:"codex", task:"只讀審查本練習專案的規格、原型及驗收證據。先看 workflows/agent-workflow-demo/README.md。列出規格差異、邊界錯誤和缺少的測試，附檔名及行號；不得改檔、嘗試利用漏洞、推送或部署。沒有成品/證據時請明確指出，別稱通過。"
  },
];
export function selectPhase(id, binding, currentSpace, currentTab, spaces, panes, clipboard, run) {
  const phase=phases.find(p=>p.id===id);
  const {space,tab,folder,claudePane,codexPane}=binding ?? {};
  const validId=x=>typeof x==="string" && /^[A-Za-z0-9_.:-]{1,100}$/u.test(x);
  const role=(p,expected)=>p?.program?.key===expected ||
      (expected==="claude" && p?.app==="claude-code") || (expected==="codex" && p?.app==="codex");
  const local=spaces.find(p=>p.id===space && p.machine===null && p.folder===folder);
  const usersTab=local?.tabs?.find(p=>p.id===tab);
  const scoped=(pane,expected)=>panes.find(p=>
    p.pane===pane && p.tab===tab && typeof p.terminal==="string" && p.terminal.length>0 &&
    p.cwd===folder && role(p,expected));
  if (!phase || !validId(space) || !validId(tab) || space!==currentSpace || tab!==currentTab ||
      typeof folder!=="string" || !folder.startsWith("/") || /[\x00-\x1F]/u.test(folder) ||
      !usersTab || !validId(claudePane) || !validId(codexPane) || claudePane===codexPane ||
      !scoped(claudePane,"claude") || !scoped(codexPane,"codex"))
    throw new Error("本機雙代理面板未就緒或位置已變更；沒有複製或送出任何內容。");
  const pane=phase.agent==="claude"?claudePane:codexPane;
  clipboard(phase.task);
  run("pane.focus",{pane});
  return phase.agent==="claude"?"Claude":"Codex";
}
