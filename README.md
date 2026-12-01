# Herdr 雙代理練習台

本機 Herdr Mod。在同一個分頁透過四個按鈕選擇已開好的 Claude Code 或 Codex 面板，練習需求訪談、OpenSpec／ADR、原型與獨立審查。不需記 CLI；在 Claude 或 Codex 面板直接用中文對話。

- 按鈕只複製固定提示到剪貼簿並切換焦點，不開新分頁、不打字、不執行或送出。請先看到代理的對話輸入框，再貼上與自行送出。
- 控制台綁定這個工作區、同一個分頁、資料夾和兩個精確 pane ID；若任一面板改成 shell、換位置或換資料夾，拒絕切換。重建面板後要重新綁定。
- 開始練習前請將 Codex 面板以唯讀模式啟動。介面不更改已存在工作階段的權限，Claude 保留原權限確認。
- 不會自動掃描或轉送聊天。使用者核定後以專案檔交接。
- OpenSpec、grill-me、pstack 需各自可用；面板標示角色不能代替技能安裝驗收。
- 練習資料與人工驗收清單：[發布交接摘要](workflows/agent-workflow-demo/README.md)。

## 本機佈局

在同一頁保留 Claude 和 Codex 各一個面板，將此 Mod 當第三個面板。Mod props 為 `{space, tab, folder, claudePane, codexPane}`；前兩項為 Herdr 識別碼，folder 為本機專案絕對路徑，後兩項為該頁的實際 pane ID。

## 本地驗證

執行 `node --test tests/workflow.test.mjs`；用已安裝的 Herdr 執行 `herdr-app check ./herdr-mod`。切換不代表代理就緒：真正練習需檢查既有登入、代理輸入框及首次確認。

Herdr 官方資料：[Guide](https://herdr.dev/guide/)。
部署目的地：已指定本機 Herdr 練習工作區；無 CD。

## 套件與權限

- OpenSpec 2.2.0：以專案範圍初始化 Claude Code 和 Codex，同一份規格，不寫全域設定。
- grill-me / grilling：Matt Pocock 的原始技能，版本鎖在 `fe3b143d813e0d9f0b22531e4e4c5f239745d643`。Claude 可叫 `/grill-me`，每輪一次列出互不依賴的問題與建議答案；Codex 若未註冊 Claude 專用 Skill 工具，直接使用 `grilling`。
- pstack-practice：從 Lauren Tan 的 pstack 選三個原始工程原則，用共用技能包裝；不是完整 Cursor 外掛，不安裝 hooks、不啟用其背景任務。來源 `43fc4fd50d73f4f32cca95cf8563a4c7b24b80c9`，授權見 docs/third-party。
- 練習資料為虛構範例。正式面試是否能用 AI，以公司當場規則為準。
