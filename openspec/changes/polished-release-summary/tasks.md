# Tasks

## 1. 規格與驗收基線

- [x] 1.1 交付 OpenSpec 增量與 ADR，執行 `openspec validate polished-release-summary --type change --strict`。
- [x] 1.2 加入 subprocess 驗收測試，執行 `python3 -B -m unittest discover -s tests -p test_release_summary.py -v`，確認未實作的公用入口造成預期紅燈。

## 2. 公用 CLI 與報告

- [x] 2.1 實作本機 JSON 讀取與結構驗證，通過省略陣列、空陣列、格式錯誤、錯誤欄位及既有報告保留的測試。
- [x] 2.2 實作共用的證據判定，通過單筆有效、欄位無效、僅一方有證據及雙方有效衝突的測試。
- [x] 2.3 實作兩種報告渲染及輸出，通過繁中內容、特殊字元純文字與 HTML 單檔的測試。
- [x] 2.4 重跑公用 CLI 測試，使用虛構樣本核對兩種報告的四種測試狀態及衝突證據。
