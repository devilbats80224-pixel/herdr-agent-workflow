# 考場可重用流程

## 題意與雙向審查
1. 我負責在 Herdr 呼叫 Claude 和 Codex；使用者只在聊天補充題意。先把目標、不可做的事和可驗收條件寫入 OpenSpec；未決問題合併成一批。
2. 一邊寫實作，另一邊獨立寫規格／反例。Claude 審規格與測試，Codex 審實作。兩邊都讀同一提交；都提出或確認問題、驗證修正、獨立給結論。
3. 若不同意，用具體輸入、預期、實際結果重現；修一版再讓兩邊各自複審。題意無法從原題與已知要求判定時，整理選項一次問使用者，不猜。兩份結論不一致或未完成，不能聲稱有共識。CLI 逾時、停在權限或等待彼此時，由 Pokadot 接手看最後成功步驟、重現、修正，另起同版複審；不放著排隊。GitHub Actions 紅燈也由 Pokadot 直接定位、先補能抓錯的反例再修、推上分支重跑，不能略過、放寬或自報通過。
4. PR 寫明基準、實際變更、已解與未解、各方審查與測試證據。最新提交的必要 GitHub Actions 全通過後才合併，不直改 main。

## 沿用文件 Demo，不綁死專案
參考版本：[document-query-demo](https://github.com/devilbats80224-pixel/document-query-demo/tree/fa21b614e3e7a8e27071e3e9883525ff07876ef3)。
- [UI](https://github.com/devilbats80224-pixel/document-query-demo/blob/main/figma_theme.py)：沿用視覺層級、共用色彩／間距、手機換行和操作尺寸。依題目選畫面，把設計接上真資料，當前狀態明確可查。不要搬整組頁面與假的示例功能。
- [CI](https://github.com/devilbats80224-pixel/document-query-demo/blob/main/.github/workflows/verify-demo.yml)：小型規格測試先驗，真瀏覽器驗關鍵路徑與狹窄版面再留證據。純前端／離線報告不強行加容器；需容器才驗真正可部署映像。
- [Vercel](https://github.com/devilbats80224-pixel/document-query-demo/blob/main/README.md)：需分享網址、適合靜態或短生命週期請求時，核對部署提交，驗真預覽與正式入口。不要照搬 Redis、金鑰或上傳上限。
- [Docker](https://github.com/devilbats80224-pixel/document-query-demo/blob/main/scripts/deploy-mac-docker.sh)：需離線、常駐、特定套件或自架時，用 CI 驗目標架構與版本，部署前試啟動，核對健康並保留回退。其他平台做同樣核對；換版不能先假定狀態會自動遷移。
- 此次練習只交付 Markdown／HTML，無 CD。真正考題未指定目的地時，合併後再問。

## Figma Make／Google Stitch 提示詞
> 為［使用者］設計［頁面／任務］：先看到［關鍵結果］，接著能［完成操作］，並能查到［來源或證據］。視覺上字級分明、留白、低飽和底色與單一主色。狀態用文字與圖示，不只靠顏色。提供 390px 手機與 1365px 桌面稿，含空白、錯誤、超長文字和資料不完整；手機不整頁橫向捲動，主要點按區至少 44px。只用虛構資料，不能替證據缺口補造內容。輸出設計稿、色彩字級間距規格、元件清單，不發佈、不改 GitHub。
