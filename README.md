# Herdr 雙代理練習台

本機 Herdr Mod。以四個按鈕開啟 Claude Code 或 Codex 的指定角色，練習需求訪談、OpenSpec／ADR、原型與獨立審查。不需記 CLI；在 Claude 或 Codex 面板直接用中文對話。

- Herdr 只負責開面板；不提供任意終端指令的聊天橋接。
- Codex 工作階段以唯讀啟動。Claude 保留原權限確認，不預核准工具。
- 不會自動掃描或轉送聊天。使用者核定後以專案檔交接。
- OpenSpec、grill-me、pstack 需各自可用；面板標示角色不能代替技能安裝驗收。
- 練習資料與人工驗收清單：[發布交接摘要](workflows/agent-workflow-demo/README.md)。

## 本地驗證

執行 `node --test tests/workflow.test.mjs`；用已安裝的 Herdr 執行 `herdr-app check ./herdr-mod`。真正啟動代理還需檢查既有登入與首次確認；Herdr 回報面板已開啟不表示代理已回覆。

Herdr 官方資料：[Guide](https://herdr.dev/guide/)。
部署目的地：已指定本機 Herdr 練習工作區；無 CD。
