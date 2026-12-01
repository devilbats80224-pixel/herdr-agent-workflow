# Document query demo

A local FastAPI document workbench. The tracked inputs in `demo/` are synthetic fixtures. No exam submissions, live API credentials, private uploads, or cloud deployment configuration are included.

Run `python -m pip install -r requirements-optional.txt`, then `python -B -m uvicorn api_fastapi:app --host 127.0.0.1 --port 8775`. Open the local `/knowledge` page.

To verify a change, run the unit tests and `node scripts/verify-browser.mjs` with Python 3.12, Node 22+, and Chrome or Chromium. The browser uses a separate profile; output is in `verification-evidence/`. The same commands run on pull requests.

## 面試官三分鐘快速啟動

底稿是原文件 Demo 的本地 FastAPI 工作台（原始提交 [`fa21b614`](https://github.com/devilbats80224-pixel/document-query-demo/commit/fa21b614e3e7a8e27071e3e9883525ff07876ef3)；本分支第一個提交為該樹的原樣匯入）。首次安裝依賴可能需網路；依賴就緒後，以下核心流程在本機執行，不需要金鑰、模型或網路，也不會觸碰原部署。Linux 若沒有中文字型，請先安裝 Noto CJK（Ubuntu：`sudo apt install fonts-noto-cjk`）。

1. 需要 Python 3.12。先用 `python3.12 -m venv .venv` 建立隔離環境，再執行 `.venv/bin/python -m pip install -r requirements-optional.txt`。
2. `.venv/bin/python -B -m uvicorn api_fastapi:app --host 127.0.0.1 --port 8775`。
3. 開 <http://127.0.0.1:8775/knowledge>，確認 <http://127.0.0.1:8775/health> 的 `mode` 是 `local_offline`。
4. 依下列各節用合成資料操作；上傳庫存在記憶體，重啟即清空。

可信度順序：先看實際程式與 CI 紀錄，再看本 README。下方「預期值」取自 `demo/` 檔案與 `tests/` 的斷言，並以手算核對；每次換 commit 都要重跑，不可沿用舊結果。

## 合成多檔上傳

只用合成資料，不要上傳任何真實文件。

- **文件**：在 `/knowledge` 一次選 `demo/docs/` 內多個檔案上傳（`DEVICE-DEMO.md`、`HANDOFF-DAY.md`、`HANDOFF-NIGHT.md`、`PDF-200.pdf`、`WORD-210.docx`）。支援 txt／md／pdf／docx／html 等；單檔上限 5 MB，副檔名不符、檔案損毀或路徑字元（如 `../`）會被拒絕（422），超限為 413。
- **表格**：在 `/analysis` 上傳 `demo/*.csv`，也可試 `production.tsv`、`.xlsx`、`.jsonl`（三者與 `production.csv` 的加權不良率一致）。
- **多檔堆疊**：自備兩個小檔 `jan.csv`（`site,total` ／ `A,9`）與 `feb.csv`（`total,site` ／ `14,A`），欄序不同但欄名相同可堆疊；加總 `total` 應為 **23**，匯出 JSON 的 `sources` 列出兩檔。同名再傳回 409；欄名不一致者會顯示「欄名不一致，未合併」，不下載。
- 刪除單一檔案不會清掉另一類（文件／表格）的上傳；可用清除鈕還原。

## 查詢可核對證據

在 `/knowledge`（來源選「示範資料」，或先上傳後選「已上傳」）逐一輸入。每個答案都應附原檔名與可展開的原文摘錄；PDF 有頁碼，Word／Markdown 不會捏造頁碼。

| 查詢 | 預期 |
| --- | --- |
| `DEMO-100 老化要做幾小時` | 連續 **4 小時**，出處 `DEVICE-DEMO.md` |
| `DEMO-100 E-402 告警條件` | 單顆電芯壓差超過 **30 mV** |
| `DEMO-100 E-402 告警後怎麼處理` | 停止出貨、掛待判標籤、通知班長 |
| `DEMO-100 交接時限` | **兩份來源互相衝突**：白班 15 分鐘 vs 晚班 30 分鐘，兩者並列，不擅自擇一 |
| `DEMO-100 保固幾年` | 文件沒寫，明示無可引用資料 |
| `SOP-999` | 設備不存在，無引用 |
| `PDF-200 ALARM-931` | `PDF-200.pdf` **第 2 頁** |
| `WORD-210 EVT-221` | `WORD-210.docx`，內容含「先關閉供電」，無頁碼 |
| `NOT-IN-SOURCE-8874` | 「查無可引用資料」，引用數為 0 |

檢索模式可切換 BM25、本機字元向量、混合；三者都不需金鑰。向量模式下 `SOP-999` 同樣查無結果。

## 表格計算

公式由使用者在頁面選擇或確認，不會因猜測而直接出結果；欄位不唯一時會要求確認（例如「收入欄不唯一」）。

**內建範例**（`/analysis?sample=…`，預期值由 CSV 手算）：

- `finance`：TWD 商品收入 **1550**、TWD 運費 −150、USD 商品收入 200、USD 運費 −20。幣別不同不會直接相加。
- `operations`：客服平均 **32**（28、36）；維修平均 **48.5**（45、52）；`T-05` 的「待補」排除並計為 1 筆非數值。
- 製造（首頁，產線 `L1`）：加權不良率 **3.40%** =（12+90）÷（1000+2000）。不是各列比率的簡單平均。

**上傳小表驗證比率**：`category,actual,target` / `A,3,10` / `A,7,30` / `B,2,0` / `C,bad,20`，選 ratio（分子 actual、分母 target、依 category 分組）：A = 10÷40 = **25.00%**；B 分母為 0 顯示無法計算；C 的 `bad` 排除（非數值 1 筆）。

**毛利率**（`/agent/calc`）：`產品,收入,成本,幣別` / `A,100,60,TWD` / `A,300,180,TWD` / `A,10,2,USD` / `B,0,10,TWD` / `A,900,,TWD`，問「各產品毛利率是多少」，採 `(SUM(A)-SUM(B))/SUM(A)`、依產品、幣別分開：A·TWD **40.00%**、A·USD **80.00%**、B·TWD 無法計算；成本空白那列排除。目前來源的檔名或解析內容變更後，舊確認表單不執行計算、舊下載連結回傳 422；不支援的算式（例如含 `__class__`）也不執行。

**計算來源位置**：在「Agent 工具」確認單一上傳表格的算式後，展開每組的「來源位置」。上述毛利率範例，A·TWD 列出 CSV 原始第 **2、3** 行，A·USD 是第 **4** 行，缺成本的第 6 行不會被列入。CSV／TSV 顯示每筆資料的結束行（跨行欄位也保留原位），Excel 用工作表列，JSON 用物件筆次，JSONL 用原始行號。JSON 匯出保留所有納入的來源位置。這不代表每個表格工具都有逐列追溯。

**加權平均**：`成績,權重` / `90,2` / `60,1`，問「成績依權重加權平均」，系統只提出 `SUM(A*B)/SUM(B)` 待確認（不直接給普通平均）；確認後手算為 (180+60)÷3 = **80**（此值為手算，不在自動測試斷言中）。

## 手機驗收

瀏覽器腳本會以行動模擬測 **320／390／430 px** 九個頁面：無橫向溢出、主導覽觸控目標至少 44 px，並在 320 px 完成多檔上傳、單檔移除與確認清空，以及驗證分組計算的幣別、百分比和來源位置能讀清楚。CI 也核對 Chromium 實際用來繪製中文標題的字型。手動驗收：用開發者工具或實機開 `/knowledge`，點「上傳管理」→ 選多個 `demo/docs/` 檔 → 查 `PDF-200 ALARM-931` 並展開來源；再開 `/agent?source=demo&model=bm25&q=加總 金額`，在 390 px 下答案區要可讀並含 `1550` 與 `TWD`。這是 Chromium 模擬證據，不代表所有手機或 Safari 實機都已測。

## 九頁主要操作驗收

GitHub Actions 附帶真 Chromium 的 `report.json`：`controlInventory` 逐頁列出檢查時看見的控制項（不代表已操作），`additionalFormFlows`、`modelTrial` 等欄記錄實際走通的流程。

| 頁面 | 實際操作與預期結果 |
| --- | --- |
| 總覽 | 同時上傳 Markdown、CSV，兩份都出現在總覽 |
| 文件檢索 | 上傳、查 PDF 原文第 2 頁、無依據拒答、手機移除與確認清空 |
| 數據分析 | 選金額、分組、幣別並加總，商品收入 TWD 1550 |
| 智慧 Agent | 讀取分組金額；確認公式後可查來源行，TWD 40.00%、USD 80.00% |
| 製造數據 | 輸入 L1、選 CSV 示範後顯示 3.40% |
| 欄位擷取 | 輸入 Asset、Status、Owner 並提交 PDF 擷取表單 |
| 本地模型 | 未選時可打字；刷新後讀取可用模型、選擇、送出、核對回覆與實際模型 |
| API 與交付 | 錯誤模型網址輸入後顯示清楚的拒絕原因，不呼叫外部 |
| 跟著做 | 點 PDF 範例，確實連到可查的引用結果 |

另驗三種手機寬度及繁中文字型；模型切換在 CI 使用本機測試替身，不下載權重。仍未逐一組合頁面每顆控制項、所有檔案類型、所有模型平台及 Safari 實機。

## 原始碼與測試來源

- 原始：原文件 Demo 提交 `fa21b614`（連結見上）。重用其文件處理、檢索與引用、版面和瀏覽器流程。
- 實作：`api_fastapi.py`（路由）、`retrieval.py`／`studio.py`（檢索）、`extract.py`／`document_io.py`（讀檔）、`calculation_plan.py`／`generic_analysis.py`（算式與表格）、`exam_cases.py`（合成題）、`demo/`（合成資料）。
- 測試：`tests/`（`test_exam_scenarios.py`、`test_multi_uploads.py`、`test_table_metrics.py`、`test_calculation_plan.py` 等）以 `python3 -B -m unittest discover -s tests -v` 執行；真實瀏覽器驗證 `node scripts/verify-browser.mjs`，流程見 `.agents/skills/verify-document-workbench/SKILL.md`。CI 以 GitHub Actions 的確切 head 為準。

## 免金鑰功能與選用模型

| 不需金鑰、可離線 | 選用（需另行設定） |
| --- | --- |
| 上傳、BM25／本機向量／混合檢索、頁碼與摘錄引用、無依據時拒答、表格統計與比率、公式確認 | 本機 Qwen 模型（Mac 本機服務）；代管 OpenAI／Gemini（`LITEON_*` 環境變數） |

沒有模型時頁面會明示無法生成，檢索結果不會被標成模型回答。詳見下方「模型切換與手機版」。金鑰不得提交、不得貼進網頁。

## Mac Docker (Apple Silicon)

GitHub CI tests the ARM64 image without any network. A green build on `main`
attaches that tested image plus its commit and checksums. The Mac CD entry
loads the artifact from the verified Actions run, validates it and binds the
web app only to `127.0.0.1:8875`. The original offline Mac bundle is unaffected.
Model-independent upload, retrieval and analysis do not need a model or internet.
The optional Mac model servers remain at loopback; the container connects
through Docker Desktop's host alias using a read-only local token mount.
No token or model weights are part of the image or CI. The upload library
remains in memory and resets on container restart.

## 靜態檢查

PR 的既有必過工作會跑 `ruff check .`（全庫 Python 語法與未定義名稱等高信號錯誤）及
`pyright --project pyrightconfig.json`（目前指定的文件讀取、表格品質、模型設定和映像識別模組，並非全庫）。
本機使用 Ruff 0.17.6 與 Pyright 1.1.414 即可重跑。擴大型別檢查範圍時請更新
`pyrightconfig.json`，不要用型別檢查取代既有測試或 Docker 驗證。

## 模型切換與手機版

### Mac 本機偵測

- 「本地模型」的試聊只留一個輸入框。可以先打問題，再從同一區挑可用模型並送出；不需要先儲存預設。儲存的聊天／文件檢索預設與本次試聊分開。
- 頁面可見時每 20 秒重新檢查，也可按「立即重新偵測」。既有兩個 llama.cpp 模型沿用原本的就緒測試。Ollama 用本機磁碟清單與 API 交叉核對；Mac 本機可設定 `LITEON_OLLAMA_MODELS_DIR` 指向已確認的 Ollama 模型目錄。LM Studio 須開啟本機服務並提供原生模型清單；只列相容格式。只有已載入且用途明確者能選；未啟動、不明格式、雲端型號不會代為執行。
- 模型不會在掃描時被啟動、下載或送問題；只連固定 loopback 服務。不是任意資料夾內所有權重都有可用服務。模型消失時不會代換。


- 「本地模型」及「智慧 Agent」顯示本次選擇，成功生成時另顯示實際使用的模型。沒有可用模型時，頁面會明示無法生成；文件檢索結果不會標成模型回答。關鍵字檢索和不依賴模型的工具仍可使用。
- 選用代管模型時，在後端服務環境提供 `LITEON_OPENAI_API_KEY` 或 `LITEON_GEMINI_API_KEY`，並用 `LITEON_CHAT_PROVIDERS=openai,gemini` 指定啟用的平台（只有一家時只填該家）。程式從支援平台的官方目錄自動列出候選，不把金鑰送至瀏覽器。目錄有列出不代表已有生成權限；嘗試生成後會標明結果，失敗的選項會停用並可重新檢查。頁面載入或目錄發現不會代你試跑生成。
- 預設 Mac Docker 交付未配置任何代管金鑰。不要把金鑰提交到 Git 或寫進映像；若對外開放，配置付費模型前應先有登入、速率限制及用量預算。代管模型只接收你輸入的生成問題，不會自動附上上傳檔案。想完全離線就維持本機模式。
- 瀏覽器測試涵蓋 320、390、430px 的九個頁面，並驗證窄版觸控上傳、移除和確認清空；這是 Chromium 證據，不等於所有手機或 Safari 實機都已測。

### Vercel 雲端版（獨立入口；不取代 Mac Docker）

Vercel 專案用同一個 GitHub 儲存庫，Root Directory 保持根目錄，框架選 **FastAPI**。按 [Vercel FastAPI 官方說明](https://vercel.com/docs/frameworks/backend/fastapi) 由 `pyproject.toml` 指到 `vercel_app:app`，依賴鎖定在同一份 `pyproject.toml` 的 `[project]`。Mac Docker 仍以原本的 `api_fastapi:app` 啟動，不吃這些設定。合併 PR 的 GitHub Actions 須先全綠，再用 Vercel 對應 commit 的部署驗收；預覽先不帶任何金鑰。

- 雲端和 Mac 共用原版工作台、導航與九個頁面。雲端不直連 Mac 的模型；本地模型、離線操作仍在 Mac。訪客可以用工作台和示範資料，但未登入不可共用網站擁有者的模型額度。
- 在 Vercel Marketplace 將免費的 Upstash Redis 連到這個專案，讓瀏覽器重新整理及雲端執行個體切換後仍能讀回。支援整組 `KV_REST_API_URL`／`KV_REST_API_TOKEN` 或整組 `UPSTASH_REDIS_REST_URL`／`UPSTASH_REDIS_REST_TOKEN`，不可彼此混用。只暫存解析後的工作台資料，原始檔不寫入 Redis，各瀏覽器隔離、兩小時到期。沒配置時上傳選項會顯示原因，不會假裝已存。
- Vercel 版每個檔案 4 MB，避免超過 Vercel Functions 的 4.5 MB 請求限制；Mac 版原有上限不變。
- 要啟用私人模型區，在 Vercel 專案 **Settings → Environment Variables** 的 **Production** 環境加入：
  - `LITEON_CHAT_PROVIDERS` = `gemini`、`openai` 或 `openai,gemini`
  - 選 Gemini 時，`LITEON_GEMINI_API_KEY` = 自己在 [Google AI Studio](https://aistudio.google.com/apikey) 建立的 API 金鑰（用 Secret/Sensitive 設定）
  - 選 OpenAI 時，`LITEON_OPENAI_API_KEY` = 自己在 [OpenAI Platform](https://platform.openai.com/api-keys) 建立的 API 金鑰（用 Secret/Sensitive 設定）
  - `DEMO_CLOUD_OWNER_PASSWORD` = 另外產生的高熵隨機密碼，32–128 位英數、`_` 或 `-`，例如自行在終端執行 `openssl rand -hex 32` 產生。**不可與任一模型金鑰相同。**
- 重新部署該 Production 版本後，以 HTTPS 開 `/owner/`，使用固定帳號 `owner` 和自己設定的擁有者密碼登入。**不要把模型金鑰輸入網頁或貼到對話、GitHub、CI 紀錄。**金鑰只由伺服器傳給各自的模型供應商；不要分享擁有者密碼，也不要在共享裝置保存瀏覽器登入資料。
- 擁有者登入後才會讀取可選模型，選定後送出一則測試問題才會生成；頁面會顯示實際回傳的模型。生成會使用所選供應商帳戶額度，建議由擁有者設定適當配額／預算警示。
- 部署後驗收：`GET /health` 顯示 `mode: vercel_cloud`；`/knowledge?q=DEMO-100+E-402` 有可引用片段；用合成檔執行上傳、重新整理、查詢與清除，確認獨立瀏覽器看不到檔案；訪客送 `POST /models/chat` 必須是 401，不能消耗 API 額度。

See [experimental TypeScript document workbench ADR](docs/typescript-workbench-adr.md) for the isolated prototype and comparison scope.
