# Ubuntu 1.4.0 使用者詞庫後端策略、損失防護與持久化驗證報告

更新時間：2026-12-03T13:52:30+08:00
開發分支：`fix/ubuntu-140-userphrase`（基於 `af9ee3987bb77dbe5f81d6b8bb5e198dcab0f70d` 修正，未合併 `main`、未推送、未建立 Tag／Release；共用目錄未更動）

---

## 1. Ubuntu 26.04 `libchewing 0.11` 警告根因與後端／格式損失防護策略

### 根因診斷
- Ubuntu 26.04.1 主機的 `libchewing3 0.11.0-1`（Rust 版）依路徑副檔名分派後端；傳入 `.sqlite` 時因編譯未啟用 sqlite3 後端，立即輸出 `[ERROR chewing::editor] Failed to load user dict: other error` 並退回純記憶體字典，導致加詞於關閉後全部遺失。
- 相同 `userphrase.dat` 檔名在兩版函式庫下內容格式完全不同：
  - Ubuntu 24.04 `libchewing 0.6.0`：SQLite3 格式（16 bytes 標頭 `SQLite format 3\0`）。
  - Ubuntu 26.04 `libchewing 0.11.0`：`TrieBuf` ASN.1 DER `SEQUENCE`（`0x30` + 長度位元組 + `0x0C 0x04 "CHEW"`）。
  - 單靠副檔名並無法讓既有資料跨版本相容。

### 損失防護策略（`fcitx5_user_dict_policy.h/.cpp` + `prepare_source.py`）
- **乾淨目錄**：依執行期偵測到的作用中後端選擇原生支援路徑（僅上述兩套已測發行版，非通用能力偵測）——`0.6.0`（無 `chewing_version` 符號）維持使用 `userphrase.sqlite`；`0.11.0`（有 `chewing_version`）使用 `userphrase.dat`。
- **既有檔案保護**：開啟前檢查實體檔案（拒絕符號連結）與魔數標頭：
  - 若於 `0.11.0` 偵測到既有的 `userphrase.sqlite`、於 `0.6.0` 偵測到既有的 `userphrase.dat`、或同檔名內容標頭不相容／無法辨識，**一律保留原檔不動（不覆寫、不自動轉換，已知格式衝突不交給引擎退回純記憶體）並拋出明確 `std::runtime_error`**。
  - 若需要從 24.04 SQLite 遷移至 26.04 `TrieBuf`，須由使用者明確處理，模組不執行自動個人檔案轉換。

---

## 2. 加強版測試與控制組驗證

### `test_userphrase_e2e.cpp` 強化項目
1. **安全暫存路徑**：移除 `remove_all(argv[1])`，改為拒絕已存在路徑／符號連結，僅於已存在父目錄下建立全新隔離子目錄。
2. **負向控制組與自動學習關閉**：全程設定 `chewing_set_autoLearn(..., AUTOLEARN_DISABLED)`，先以 `chewing_userphrase_lookup` 確認合成詞彙加詞前不存在；對照「完全相同按鍵路徑但不按 `Ctrl+2`」的空白控制組，重開後 `chewing_userphrase_lookup == 0` 且候選列表中不出現該詞。
3. **精確詞長、方向與重建讀回**：驗證 `Ctrl+2/3/4/5`（向前 `AddPhraseForward=True` + `Home`）與 `Ctrl+2`（向後 `AddPhraseForward=False`）之精確 2/3/4/5 字詞長、銷毀並重建 `fcitx::Instance` + `ChewingEngine` 後以 `chewing_userphrase_lookup == 1` 與原生候選列表（`Down`）讀回，並確認未建立原版個人詞庫路徑。另建的 fallback 工程詞庫未匹配合成中文詞，這不證明實際載入170筆目錄的完整隔離。
4. **受控 `Ctrl` 停用突變證明**：於一次性複製來源 `eim_noctrl.cpp` 停用 `chewing_handle_CtrlNum`，編譯執行 `test_userphrase_e2e` 立即失敗（`CTRL_DISABLED_EXIT_CODE=134`）。

### 實測結果摘要
- **Noble 24.04.5 LTS PRoot（`GCC 13.3.0`、`Fcitx5Core 5.1.7`、`libchewing 0.6.0`）**：
  - Release addon 編譯與 staging：**PASS**
  - C++ 契約單元測試：**21 組 PASS**（`f_hold` 8、`app_rules` 3、`engineering_lexicon` 3、`ollama` 2、`user_dict_policy` 5）
  - `test_f_hold_e2e`：**10 項 PASS**
  - `test_parity_e2e`：**4 項 PASS**
  - `test_140_e2e`：**24 項 PASS**
  - `test_userphrase_e2e`：**5 項 + 無 Ctrl 負向控制組 PASS**
  - `test_ollama_lifecycle`：**4 項 PASS**
  - `test_isolated_context`：**PASS**（於乾淨 24.04 建立 `userphrase.sqlite`）
- **主機 Ubuntu 26.04.1 LTS（`libchewing3 0.11.0-1`、`Fcitx5 5.1.19-1`）**：
  - `unit-user_dict_policy`（GCC 15.2.0 `-Wall -Wextra -Werror`）：**5 組 PASS**
  - `test_f_hold_e2e` (10)、`test_parity_e2e` (4)、`test_140_e2e` (24)、`test_userphrase_e2e` (5 + 無 Ctrl 負向控制組)、`test_isolated_context` (1)：**全數 PASS**，**零 `Failed to load user dict: other error` 警告**。
- **跨函式庫同路徑／不相容格式損失防護實測**（`cross-lib.log`）：
  - 24.04 `userphrase.sqlite` 於 26.04 開啟：明確拒絕（exit 134），原檔逐位元組不變。
  - 24.04 SQLite 內容偽裝為 `userphrase.dat` 於 26.04 開啟：明確拒絕（exit 134），原檔逐位元組不變。
  - 26.04 `userphrase.dat` 於 Noble 24.04 開啟：明確拒絕（exit 134），原檔逐位元組不變。
- **安裝器測試（`test_installer.py`）**：已擴充同時檢查 `userphrase.sqlite` 與 `userphrase.dat` 保留，Codex 對最終 `1.4.0-dev.ubuntu.3` 候選包在26.04主機及24.04 Noble非root隔離環境分別實際執行，兩邊均 **19/19 PASS**；日誌為 `host-installer.log`、`noble-installer.log`。

### 限制與 `NOT_RUN`
- 桌面實鍵、Wayland／X11、候選窗、跨應用切換、真實本機 Ollama daemon：**`NOT_RUN`**，不宣稱 `1.4.0` 正式版就緒。
- 保留既有 `1.4.0-dev.ubuntu.1` 與 `1.4.0-dev.ubuntu.2` 產物未覆寫。

## Codex 複審與搬移恢復

使用者於測試過程將建置資料夾搬到 `/home/defu/Documents/project/ckai-ubuntu24-build`；來源、rootfs、測試日誌均完整，並非刪除。舊路徑暫時以相容連結接回。固定 PID 暫存測試已改成 mkdtemp，拒絕刪除其他既存目錄。檔頭檢查不代表完整資料庫內容校驗，不能聲稱拒絕所有損毀或排除所有引擎 fallback。跨後端測試 exit134 是測試執行檔直接呼叫而未捕捉例外；不能據此宣稱整個 Fcitx 崩潰或已驗證桌面提示。

AGY 修正回合 `b4de2386-9dcb-4505-aaaa-bd3862db0f79` 未回傳指定完成標記，控制中心標示 UNKNOWN；已 reconcile，沒有重送任務。現存來源與日誌由 Codex 獨立審查並收尾，不將此回合標成 AGY 自動驗收通過。

Codex 收尾：修正後的5組詞庫政策單元測試已在26.04主機與24.04 Noble各通過一次；原始headless、跨後端及Ctrl負向變異日誌已保存於 `ubuntu-140-userphrase-review/`。最終安裝器結果見上述兩份新增日誌。

## 最終交付（2026-12-03T14:04:25+08:00）

- 套件：`AI-Chewing-Ubuntu24.04-amd64-1.4.0-dev.ubuntu.3.tar.gz`，220006 bytes。
- 封裝來源：`cbaec48101a19427e6fb5a957fa5dee47032b869`，來源乾淨且BUILD_COMMIT已核對。
- SHA-256：`e6df04293b2d137e298656519648a3380974f9815e429769a78bc3d3ae81723a`。
- 27項manifest雜湊、精確檔案集合及ELF AMD64通過。Noble Release增量重建通過。
- 使用者交付：`/home/defu/Documents/project/releases/AI-Chewing/1.4.0-dev.ubuntu.3/`。沒有安裝、重啟Fcitx、合併main、推送或發布Release。
- 使用者最新規則已寫入 `/home/defu/Documents/project/AGENTS.md`。AGY訊息通道因修正回合UNKNOWN而拒絕新訊息，規則通知已備妥但未送達；不宣稱AGY確認收到。沒有清除鎖或重送舊任務。
