# Proposal

## Why

交接讀者需要從同一批虛構發布資料辨識測試結果、證據缺口及後續處理事項。離線可讀的兩種輸出方便在 PR 與現場展示時查閱同一份判定。

## What Changes

- 加入 Python 3.11+ 標準庫 CLI，讀取本機 JSON 並產生繁體中文 Markdown 和單檔 HTML。
- 讓兩份報告都呈現版本、變更、測試與證據、風險、下一步。證據欄位無效時標記「未驗證」，有效結果互相衝突時標記「待釐清」並保留雙方證據。
- 空白或結構無效的輸入以非零狀態退出，在 stderr 顯示可讀錯誤，且不產生新報告。

## Capabilities

### New Capabilities

- `release-summary` 提供本機發布資料驗證、證據判定和一致的雙格式輸出。

### Modified Capabilities

## Impact

公用介面位於 `workflows/agent-workflow-demo/release_summary.py`，由 `tests/test_release_summary.py` 透過 subprocess 驗收。報告由使用者指定的輸出目錄接收，可在離線環境開啟。
