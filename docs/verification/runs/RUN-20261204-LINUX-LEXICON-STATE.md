# Linux 詞庫開關與原生候選分頁修正

更新時間：2026-12-04T16:19:41+08:00

來源：`fix/linux-lexicon-state`，基準 `d034cf7`。隔離測試位置為
`/home/defu/Documents/project/ckai-ubuntu24-build/work/lexicon-state-verify`。

## 行為

- 英文與工程候選開關真正停用內建、資源、個人工程詞與常用英文；管理詞庫仍受它自己的 enabled 控制。每次重載清除舊的非管理索引，刪除來源檔案不再留下舊候選。
- 合法 `version: 1, terms: []` 清空對應索引。語法錯誤、缺欄位、無效詞項或小數版本拒絕載入；單獨載入失敗不覆寫現有索引，也不寫回來源檔案。完整設定重載則從安全預設重新讀檔。
- 原生 CandidateWord 的索引原本已是當頁位置，不應再依 Fcitx 全域每頁數換算。現在直接送當頁已設定的選字鍵，保留原生 libchewing 行為。
- Windows 發布 1.5.0 的 `0060-feat-input-persist-native-phrases-and-accelerate-saf.patch` 使用 `CandidateSnapshot::native_chinese`；本輪維持中文原生選單，不將管理中文詞自動加入。管理中文資料可編輯與交換不代表已接入原生私人詞庫。

## 驗證

| 測試 | Noble PRoot 24.04 / libchewing 0.6 | 主機 26.04 / libchewing 0.11 |
|---|---:|---:|
| 工程詞庫契約（含空陣列、錯誤、小數版本） | 3 組 PASS | 3 組 PASS |
| 管理詞庫 runtime（含獨立開關與 SHA vectors） | 3 組 PASS | 3 組 PASS |
| Common English 完整 50k 詞庫 / 2,839 前綴 oracle | 4 組 PASS | 本輪未重跑 unit |
| 英文 addon（含開關、空檔、刪除檔案） | 7 組 PASS | 7 組 PASS |
| 原生 PageSize 9 / 全域 5，前兩頁第六項 | 6 組 PASS | 6 組 PASS |

原生分頁分別驗證候選點選回呼、數字 6、游標 Enter，確認保留原生未送出的組字，不產生額外 commit。主機使用 Noble 編譯的同一 addon 物件與測試程式，連結主機 runtime；主機的獨立 C++ 契約則以主機編譯器編譯。測試均使用新合成 HOME/XDG，無顯示器、無桌面輸入法重啟、無私人庫讀取。核心初始化的 keyboard-us 找不到訊息來自 `--disable=all`，測試直接呼叫待測 addon，並非 GUI 驗證。

重用入口：`adapters/fcitx5/ubuntu/test_common_english.sh SOURCE BUILD NEW_HOME` 與 `test_native_selection.sh SOURCE BUILD NEW_HOME`。

曾嘗試絕對索引 `chewing_cand_choose_by_index`：Noble 通過，但 0.11 第二頁選錯，對應失敗日誌保留於 `linux-lexicon-state/rejected-absolute-api-host.log`。最終改用兩版都經驗證的原生當頁選字鍵；最終通過日誌為 `noble-final.log` 與 `host-final.log`。

## 保留與限制

非發布的中文管理候選 prototype 完整保存於 `feature/linux-managed-chinese@d965a8b`，未納入此修正分支。其功能不屬 Windows 1.5.0 目前選字契約。

GUI、實體鍵盤、Wayland/X11：NOT_RUN。未安裝、未改 live config、未碰 Kanata、未發布。
