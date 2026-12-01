# 發布交接摘要

## Purpose

讓交接讀者可在離線環境從同一份虛構發布資料查閱版本、變更與風險，清楚辨識測試證據是否齊全、結果是否互相衝突，以及接續工作。

## ADDED Requirements

### Requirement: 讀取發布資料

CLI MUST 從本機檔案讀取 UTF-8 JSON 物件。頂層 `version` 必須為含非空白內容的字串。`changes`、`risks`、`next_steps` 各為字串陣列，`tests` 為物件陣列。這四個陣列省略時各視為空陣列。

#### Scenario: 僅提供版本或明確提供空陣列

- **WHEN** 資料提供有效版本，四個陣列全部或部分省略，或明確提供空陣列
- **THEN** CLI 成功產生雙份報告，保留版本且空欄目不含項目或測試結果

### Requirement: 依據測試欄位判定結果

CLI MUST 以非空白字串 `name`、值為 `pass` 或 `fail` 的 `status`、非空白字串證據編號 `evidence` 判定單筆測試。三欄皆有效時，報告顯示對應的「通過」或「失敗」及證據編號。任一欄缺漏或無效時，該筆標為「未驗證」。

#### Scenario: 測試附有證據

- **WHEN** 測試的三個欄位皆有效
- **THEN** 兩份報告都呈現該測試的名稱、對應判定及證據編號

#### Scenario: 口頭通過缺乏證據

- **WHEN** 測試宣稱 `pass` 但省略 `evidence`，或任一證據欄位無效
- **THEN** 兩份報告都標示該筆為「未驗證」，並照常處理其他有效測試

### Requirement: 保留同名測試的衝突證據

CLI MUST 在同名測試同時有有效的 `pass` 和 `fail` 記錄時，將該名稱的結果標為「待釐清」，保留雙方的狀態和證據編號。

#### Scenario: 有效的通過與失敗互相衝突

- **WHEN** 同名測試一筆附通過證據，另一筆附失敗證據
- **THEN** 兩份報告都顯示「待釐清」，可看出每個證據編號各自對應的原始結果

#### Scenario: 只有一方提供有效證據

- **WHEN** 同名測試有一筆有效通過，另一筆宣稱失敗但缺少證據
- **THEN** 兩份報告保留有效的通過和證據，並把缺證據的一筆標為「未驗證」

### Requirement: 產生繁體中文離線雙格式報告

CLI MUST 支援 `python3 workflows/agent-workflow-demo/release_summary.py INPUT --out-dir DIR`，成功時在指定目錄寫入 UTF-8 的 `release-summary.md` 與 `release-summary.html`。雙份報告須一致呈現版本、變更、測試及證據、風險、下一步。HTML 必須是自足單檔，生成與閱讀無須網路。所有輸入字串只作為報告純文字。

#### Scenario: 兩種格式都收錄發布交接內容

- **WHEN** 輸入含有版本、變更、測試、風險及下一步
- **THEN** 兩份報告均呈現這些內容和相同的測試判定
- **AND** HTML 可直接從本機檔案開啟且不載入外部資源

#### Scenario: 文字含 Markdown 和 HTML 特殊符號

- **WHEN** 輸入文字含有 `&`、HTML 標籤形狀或 Markdown 連結形狀
- **THEN** 閱讀兩份報告可見原文字，這些輸入字元不會形成標籤、連結或可執行內容

### Requirement: 無效發布資料不產生報告

CLI MUST 在輸入空白、無法讀取、JSON 格式錯誤，或頂層結構無效時以非零狀態退出，將可讀錯誤寫到 stderr，且不建立新報告或覆寫既有報告。

#### Scenario: 無資料或 JSON 無法解析

- **WHEN** 輸入為空檔、全空白或格式錯誤的 JSON
- **THEN** CLI 以非零狀態退出，stderr 描述輸入問題，兩個報告檔皆未新建

#### Scenario: 頂層欄位型別錯誤

- **WHEN** 頂層缺少有效版本、不是物件，或陣列欄位的容器或項目型別不符
- **THEN** CLI 以非零狀態退出，stderr 描述欄位或結構問題，既有報告內容完整保留
