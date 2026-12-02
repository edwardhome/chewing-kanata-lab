# Windows 1.4.0-dev.1 輸入、詞庫與設定驗證

更新時間：2026-12-03T00:00:37+08:00

本輪使用者要求直接修正 F 快按、Ctrl＋數字詞組記憶、中文與英文工程候選分流，以及設定頁整理。使用者確認快按失敗的是上排數字 2；其預設 F 層輸出為 @，不是 M 鍵的 2。安裝與實體按鍵驗證由使用者執行。本輪沒有合併 main、推送、建立 Tag 或發布 Release，也沒有安裝或重啟使用者輸入法。

## 來源與交付

| 項目 | 已封裝來源 |
| --- | --- |
| Root | `df1edfc795b0f45dec2b3bf7236e121f9f7412f8` |
| Windows TSF | `cdedb8036e8ce45dba9851f6af1a3377fda670e9` |
| Preferences | `c7e5ba8aa5dc64a70d6c9a8da657581efbe205bc` |
| 開發分支 | `feature/windows-input-refinement-1.4` |
| 套件 | `AI-Chewing-Windows-x64-1.4.0-dev.1.zip` |
| 大小 | 11,095,164 bytes |
| SHA-256 | `427f15120fbc6c8e32bb1ba16a2476aab5528c648a689163a535773c5b7bbc21` |

本機交付：`/Users/defu/Documents/AI-Chewing/1.4.0-dev.1/`。
Synology 本機同步目錄：`Codex-Handoff/AI-Chewing/1.4.0-dev.1/`；檔案複製後逐一讀回雜湊一致。Zbook 是否已完成雲端同步為 **NOT_VERIFIED**。

Windows 建置位置：指定共用專案下 `.cache/input-140` 隔離 worktree。共用根目錄仍在乾淨的 `main@2f6c2cd075492f44bb9c565a95e4a87bfcef3915`。原始巢狀 native 與 preferences 分別維持穩定版 `f192c2b9`、`94e1c2f0`，皆乾淨；未切回其歷史上游 main。開發 worktree 的三個儲存庫也皆乾淨。

## 已完成變更

- 標準注音、未模擬其他英文配置、中文原生組字、無修飾鍵、F 仍按住時，非衝突映射鍵可在長按門檻前進層。U＝ㄧ與 M＝ㄩ保留延遲；英文／ASCII 組字、其他配置仍沿用保守規則。使用本次按鍵事件的 F 狀態及時間戳，不依賴延遲執行時的全域按鍵狀態。既有 Shift＋F、模式／焦點取消及映射快照規則保留。
- 中文候選使用原生序列、頁碼與索引；英文／工程候選不再插入此序列。既有共用中文資料保留，這版不自動注入中文選單。
- 原生詞庫統一至 AI新酷音自己的 `ChewingDev/v4/user_dict.csv`。舊巢狀 `chewing.dat/v4/user_dict.csv` 先備份再合併，正規路徑權重優先；遷移標記避免刪除後舊詞復活。原檔不刪除。讀取錯誤不視為空詞庫。
- 手動 Ctrl＋2～9 按實際組字與方向存詞；取消候選選取會還原游標，不提交反白候選。明確重新加入會取消此詞先前的禁止狀態。寫入並讀回成功後才顯示成功提示。
- 原生 Editor 的持久化由可回報錯誤的包裝層接管，使用非阻塞檔案鎖、三方合併及寫入後驗證，避免舊應用快照覆寫別的應用新增詞。讀取正常但暫時不可寫時仍能組字，保存失敗會提示並重試。一般注音／游標鍵不序列化整個詞庫。
- 工程目錄由 104 筆擴增為 170 筆：26 筆字母、24 筆常用英文、8 筆縮寫及 8 筆化學式。原始輸入優先、數字化學式精確匹配，不自動將 H2O 改成 H2O2。未讀寫使用者私人詞庫來建立內建資料。
- 移除三個舊 Shift 大寫／快捷符號選項與對應過時入口；F 延遲放至 F 分層映射，首字母長按轉小寫放至打字行為。進階設定展開，頁籤維持單列，內容可捲動，底部操作按鈕固定。

## 實際驗證

| 驗證 | 結果 | 證據／範圍 |
| --- | --- | --- |
| 政策核心 | PASS：228 passed / 0 failed | `policy-tests.log`，含 F 條件、候選分流及工程資料 |
| Windows 原生 workspace | PASS：161 passed / 0 failed / 1 ignored | `native-tests.log`；ignored 是下一列需公開字典的整合測試 |
| 公開字典完整 Editor 往返 | PASS：1 passed / 0 failed | `native-public-dictionary.log`；明確執行該 ignored 測試 |
| Windows 原生 Release | PASS | `native-release.log`，`cargo build --locked --offline --release --workspace` |
| 設定前端建置 | PASS | `npm ci --offline --ignore-scripts`；最終版本 `npm run build`，2166 modules。保留既有 bundle 大小警告，未做 GUI 驗證 |
| Windows 設定 Release | PASS | `preferences-release.log`，使用最終 native 來源重建 |
| Native 全部 63 patches 重播 | PASS | `windows-chewing-tsf-replay.log`；最終 tree `bf5def3db326487f2f507c96dcc1160d5f25ca13` |
| Preferences 全部 37 patches 重播 | PASS | `windows-chewing-preferences-replay.log`；最終 tree `ae26e21f5d5ecb817af72546d15c9023c219bfb6` |
| Windows 來源對齊 | PASS | 兩個 `apply_*_patches.ps1 -Check`；`windows-handoff.log` |
| 套件前置檢查 | PASS | `do_install.ps1 -ValidateOnly`；未修改安裝狀態 |
| 套件完整性 | PASS | ZIP CRC、29 個清單檔案 SHA-256、精確檔案集合、3 個 PE AMD64；`package-verification.json` |
| DLL／設定程式版本 | PASS | 兩者 ProductVersion/FileVersion 均為 `1.4.0-dev.1` |
| 安裝、Windows GUI、Zbook 實體按鍵 | NOT_RUN | 使用者操作 |

合計 390 項測試執行通過。原生測試使用隨機暫存目錄；完整往返僅讀取穩定版套件內具名公開字典檔案，不讀取真實私人詞庫。測試涵蓋使用者截圖的向後選詞與頻率排序、2／3／4／5 字存詞、候選開啟時保留組字、重開 Editor 找回詞組、讀取受限與鎖競態、遷移備份、跨 Editor 新詞合併及歷史衝突另存。

首次 locked build 揭露版本替換誤改第三方 bitflags 鎖定版本；已在 native `087df82` 與 preferences `c7e5ba8` 修正，最終離線 locked 測試與編譯全部通過。沒有更新第三方鎖定版本來迴避錯誤。

原始測試／編譯／重播日誌存於相鄰 `input-refinement-1.4.0-dev.1/`。`SHA256SUMS.txt` 記錄每份證據的雜湊。

## 協作與已知限制

AGY 在既有 WorkstationX 程序完成一次唯讀規格審查，回執 `ckai-input-140-review-60dc907424` 為 REPLIED；沒有建立重複 AGY 程序。AGY 指出 U/M 意圖、事件時間與放鍵順序、Ctrl 詞長和保存競態。實作拆分給三個 Codex 協作者，主代理整合 F 行為、補測、重播及封裝驗收。沒有將 AGY 規格回覆宣稱為其實作或測試結果。

- 同時多個應用更新自動學習統計時，現有上游沒有可用的合併介面。保留目前正式歷史，衝突歷史寫至經讀回驗證的 `history-pending-<UUID>.bin` 並提示，尚不自動合併。手動詞彙 CSV 可合併保存。
- 舊 v3 二進位 `chewing.dat` 原樣保留，本次不遷移；只處理兩個 v4 CSV 位置。
- 其他應用新增詞會重新載入；外部任意既有詞權重修改需重建 Editor 才完全反映。
- 本次沒有重寫既有「超過門檻後遺失 F key-up」恢復路徑，不能宣稱涵蓋所有輸入事件遺失情況。
- 真正快按手感、視窗焦點及設定頁縮放仍需使用者在 Windows 驗證。Mac 專案與 Kanata 配置未修改。

建議使用者依交付目錄的 `測試說明.txt` 操作，優先驗證 F＋上排 2、U/M 注音保護、Ctrl＋2～5 跨應用存詞，以及移動後的兩個延遲設定。正式 1.3.2 保持不變。
