# 發布交接摘要工具

把虛構的版本交接資訊轉成兩份一致的繁中報告。Markdown 適合貼進 PR；HTML 適合直接打開展示、查看或列印。這是限時實作練習，不是正式考題，也不含真實公司資料。

## 三步操作

1. 使用 Python 3.11 或更新版本；不必安裝套件。
2. 在專案根目錄執行：

   ```sh
   python3 workflows/agent-workflow-demo/release_summary.py \
     workflows/agent-workflow-demo/examples/release-demo.json --out-dir /tmp/release-demo-output
   ```

3. 看 `release-summary.md`，或用瀏覽器開同目錄的 `release-summary.html`。HTML 是單檔，不用登入、網路或伺服器。

## 結果不等於證據

- **通過／失敗：** 測試名、結果和證據編號必須齊全。
- **未驗證：** 欄位不全；即使輸入寫了 pass，也不能當通過。
- **待釐清：** 同名測試有證據支持不同結果；保留雙方，不自動挑較好的。
- 工具整理的是你提供的證據編號，不向外查 CI，也不替你聲稱那些編號真實可信。
- JSON 格式錯誤、空白資料或缺版本時，會回明確錯誤，不產生新報告。

## 驗收

```sh
python3 -m unittest discover -s tests -p test_release_summary.py -v
```

查看 [設計決策](ADR-001.md) 了解為什麼共用同一份判定、但分別輸出 HTML 和 Markdown。範例刻意包含四種狀態，可用來演示差異。
