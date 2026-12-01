import { appendFileSync } from "node:fs";

const entries = {
  verify: [
    ["checkout", "取出候選提交", "可讀取 PR 合併候選"],
    ["python", "Python 版本", "可啟動指定 Python"],
    ["node", "Node 版本", "可啟動指定 Node"],
    ["dependencies", "應用依賴", "固定依賴安裝成功"],
    ["toolchain", "檢查工具", "固定版 lint 與型別工具可用"],
    ["lint", "程式格式", "無 lint 錯誤"],
    ["types", "Python 型別", "無型別錯誤"],
    ["browser_syntax", "瀏覽器腳本", "語法正確"],
    ["deploy_syntax", "Docker 部署腳本", "Shell 語法正確"],
    ["unit", "應用回歸", "全部通過，含換檔後舊確認失效及三種排除理由一致"],
    ["fonts", "繁體中文字型", "安裝測試所需的 Noto CJK"],
    ["local_web", "本機 Chromium", "上傳、引用、計算、匯出和手機操作通過"],
    ["local_model_web", "本機試聊與模型清單", "無預設模型時可輸入；選擇後送出並顯示實際模型"],
    ["cloud_web", "雲端入口模擬 Chromium", "走雲端入口時仍可完成同樣流程"],
    ["artifact", "留存驗收證據", "產物可上傳"],
  ],
  docker: [
    ["checkout", "取出候選提交", "可讀取 PR 合併候選"],
    ["docker_smoke", "ARM64 離線啟動與核心路徑", "容器可啟動並完成離線煙霧測試"],
    ["package", "打包已驗映像", "main 產物與雜湊可產生"],
    ["artifact", "上傳映像產物", "main 產物可查回"],
  ],
};

const statuses = JSON.parse(process.env.STEP_OUTCOMES || "{}");
const steps = entries[process.argv[2]] || [];
const index = steps.findIndex(([id]) => statuses[id]?.outcome === "failure");
const [, label = "未辨識", expected = "所有必要步驟完成"] = steps[index] || [];
const lastPass = steps
  .slice(0, index < 0 ? undefined : index)
  .filter(([id]) => statuses[id]?.outcome === "success").at(-1)?.[1] || "無";
appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### 驗收未通過

- 失敗步驟／案例範圍：${label}
- 預期：${expected}
- 實際：${index < 0 ? "未取得失敗步驟狀態" : "步驟回報 failure"}
- 最後成功：${lastPass}；最早失敗：${label}
- 未在摘要中推測根因；請看該步驟的第一個失敗斷言或錯誤。
`);
