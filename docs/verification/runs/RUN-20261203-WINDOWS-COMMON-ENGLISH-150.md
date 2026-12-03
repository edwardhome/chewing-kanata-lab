# Windows 1.5.0-dev.1 常用英文補全驗收

更新時間：2026-12-03T14:56:38+08:00

使用者授權新增50,000個常用英文單字及排序，工程詞、中文選字不得受影響，部分工作交AGY，Codex驗收後提供測試包，安裝由使用者自行處理。本次沒有安裝／重啟、合併main、推送、Tag或Release；Mac與已移交的Linux工作未修改。

## 最終行為

- 沿用既有Shift英文組字入口，2–32個純ASCII英文字母提供前綴補全；支援小寫、首字大寫及全大寫。直接英文透傳模式維持原樣。
- 原文仍是第0項，最多8個額外候選，必須明確選取才補全；游標不在末尾、數字／符號或混合大小寫識別符不加入一般英文候選。
- 原使用者／工程／legacy／shared候選生成順序保持不變；新的一般英文只補剩餘空位。中文原生候選不經一般英文詞表。
- 詞表恰50,000個唯一拼寫，包含詞形變化，並非50,000個詞根。以SCOWL拼字資料及wordfreq 3.1.1歷史詞頻篩選排序，未宣稱語言覆蓋率；沒有加入個人打字蒐集、背景AI、中文釋義或自動改字。
- 資料、來源版本、完整授權及重建方式位於`policy-core/resources/common-english/`，並隨包提供7個`english-common-*`檔案。工程目錄原檔與私人詞庫未改。

## AGY分工及驗收界線

沿用WorkstationX已登記持續AGY對話`7985cc74-9748-47c7-9417-393122184633`與PID8056，沒有為每項工作建立新程序或重啟服務。三項訊息均收到真實REPLIED：

1. `ckai-english-50000-design-20261203-01`：候選隔離、索引及反例設計。
2. `ckai-english-50000-tests-20261203-01`：四項Rust整合測試草稿。Codex對照實際API，修正Select應先回Updated、再按Enter才Commit，以及私有欄位改用Snapshot API；沒有為草稿更改產品行為。
3. `ckai-english-50000-implementation-review-20261203-01`：對所描述的索引與整合邏輯提出覆蓋缺口；補上重疊去重補滿8格、大小寫以及32／33字元邊界測試。

AGY本次沒有在工程worker執行修改或測試；REPLIED是通訊及草稿證據，不是工程Verification。實際程式整合、修正、建置及以下測試由Codex執行。第三項也不是對儲存庫完整diff的獨立審查。原始回覆及雜湊見`windows-1.5.0-dev.1/agy-review-evidence.json`。

## 已執行驗證

| 項目 | 結果 |
| --- | --- |
| Windows policy-core Release全targets、unified-sqlite | 238 PASS、0 FAIL、0 ignored；15個harness摘要含無測試examples，不把重跑累加 |
| 本次新增測試 | 10項，含4項詞表／索引unit tests及6項實際ASCII／詞庫整合tests，已含於238項 |
| 詞表完整性 | 50,000唯一單字、0–49,999唯一rank、manifest SHA一致；資料736,383 bytes |
| 排序oracle | 全676個雙字母及抽樣長前綴，與獨立全掃描依rank排序結果一致 |
| 固定來源重建 | words.tsv與manifest.json第二次產生逐位元組一致 |
| 原工程／既有候選比較 | 1,404個公開／合成查詢，1,307個既有候選的文字、註解、順序全部保持；新項只在其後補空位 |
| 工程目錄原檔 | engineering-terms.json與catalog-curation.md相對基準main未改 |
| Native Release / Preferences Release / 前端build | PASS，保留既有dead-code／linker／bundle大小warnings |
| Native完整patch重播 | 70項，tree `f89de4e332293b242cafbd4287ea42547dac8669` |
| Preferences完整patch重播 | 42項，tree `4113a291403d90744a8d6cb72ab9e1c0a1f1b14e`；既有兩處patch空白warning不影響tree一致 |
| 套件ValidateOnly | PASS，未做安裝變更 |
| ZIP CRC／manifest | 36個檔案雜湊、精確檔案集合PASS；7個新增英文資料及授權與來源逐位元組相同 |
| AMD64 PE | 3項PASS |
| 與正式1.4.1相比既有靜態payload | 排除執行檔及版本manifest後25項逐位元組相同 |
| Synology本機交接副本 | ZIP及說明讀回雜湊一致；Zbook同步狀態NOT_VERIFIED |
| Windows應用實鍵／GUI／安裝 | NOT_RUN，由使用者自行安裝驗收 |

合成查詢效能：Windows核心初始化4.126 ms；13,000次查詢p50為0.0116 ms、p95為0.0244 ms、p99為0.0283 ms，最大0.3186 ms。這是核心microbenchmark，不是應用焦點、視窗繪製或實體鍵盤延遲。

## 來源與交付

- 已發布基準main：`a813c2ef9160fe064ae35c851df087eaf1dcc043`（1.4.1）。
- 功能提交：`db113cdf27c37c6fb0599c8198a5dd78f39f4631`。
- 封裝root：`06919d99d8f7fe696b930ccc6bb9cc8d57b358f3`（補強測試後；本驗收紀錄為其後的純文件提交）。
- Native：`5891c264d0d3bdaf862d72af14f03cddac9b8483`。
- Preferences：`d40a28d8ad7bcb979d35e6b26bec268aa94cdd11`。
- 三個開發儲存庫均保留於`codex/common-english-50000`，native與preferences本次只變更版本識別；產品邏輯變更位於外層policy-core。
- ZIP：`AI-Chewing-Windows-x64-1.5.0-dev.1.zip`，12,216,540 bytes。
- SHA-256：`99fc28d16506f2c516b2302e894b1e04a1504e3a985dba0874d5530945c2401a`。
- Mac交付：`/Users/defu/Documents/AI-Chewing/1.5.0-dev.1/`。
- Synology本機：`Codex-Handoff/AI-Chewing/1.5.0-dev.1/`。
- WorkstationX交付：`C:\Users\Defu\Documents\AI-Chewing\AI-Chewing-Windows-x64-1.5.0-dev.1.zip`。
- WorkstationX指定共用root保持乾淨main，巢狀共用來源保持既有穩定產品分支；實作在原有`.cache/input-140`隔離工作樹。六個儲存庫狀態見`handoff-state.json`。沒有切換巢狀儲存庫到歷史upstream main。

## 使用者待驗收

完整解壓縮、儲存工作後由使用者執行`install_ime.bat`，重新開啟測試應用。用既有Shift英文組字測試`proj`／`Proj`／`PROJ`、`conf`／`me`，確認原文在第一項、接受及Esc恢復、游標編修行為。確認`H2O`／`H2O2`／`CH4`／`SiO2`及個人工程詞仍優先，再試中文空白選字、Ctrl+2–5存詞、F分層與Shift。密碼欄仍走原系統旁路，不蒐集其內容。詳細步驟隨ZIP附於`安裝說明.txt`。

原始證據位於`windows-1.5.0-dev.1/`，文字以UTF-8／LF保存，另附SHA256SUMS。本報告沒有把建置／核心測試推論為GUI實測成功。
