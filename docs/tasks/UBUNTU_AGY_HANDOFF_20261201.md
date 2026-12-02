# Linux AI 新酷音（Ubuntu 24.04）AGY 開發交接與分階段計畫

> 2026-12-03 更新：使用者已授權發布 Linux 測試更新；新隔離分支 `feature/ubuntu-1.4.0-preview` 整合為 `1.4.0-dev.ubuntu.1`。本頁後續保留當時交接，最新結果見 [Ubuntu 1.4 驗證](../verification/runs/RUN-20261203-UBUNTU-140-PREVIEW.md)。

更新時間：2026-12-01（Asia/Taipei）  
接手對話：`8f0d8d71-18c6-4d44-8207-6394093eee4a`（WorkstationY / AGY）  
開發分支：`feature/ubuntu-f-hold`（自 `main` `4e2fc65d1872c8533ee82ab65cde5aec954aa26a` 建立）

---

## 1. 接手確認與實際來源

已於 WorkstationY 完成本機檔案、Git 狀態與 Ubuntu 24.04 Noble PRoot 建置環境確認：

- **開發主線**：`/home/defu/Documents/project/chewing-kanata-lab`
  - 基準 `main`：`4e2fc65d1872c8533ee82ab65cde5aec954aa26a`
  - 已建立隔離開發分支：`feature/ubuntu-f-hold`
  - 已設定本 repo `user.name = AGY`（`user.email` 尚未於 repo/global 設定，提交前需確認或依規則保留既有設定）
- **Ubuntu 24.04 PRoot 建置環境**：`/home/defu/ckai-ubuntu24-build`
  - 入口：`/home/defu/ckai-ubuntu24-build/enter.sh <command>`（`PROOT_NO_SECCOMP=1` 已設定，`/work` 對應 `/home/defu/ckai-ubuntu24-build/work`）
  - 實際版本：`Ubuntu 24.04.5 LTS`、`g++ 13.3.0`、`cmake 3.28.3`、`ninja 1.11.1`、`Fcitx5Core 5.1.7`、`chewing 0.6.0`
- **已發布預覽保留區**：`/home/defu/ckai-ubuntu24-build/work/release-131/`
  - `AI-Chewing-Ubuntu24.04-amd64-1.3.1-dev.ubuntu.1.tar.gz`（SHA-256: `4b5243217105dfb21895823db6221135f34687907c6336bbcb437f43f62cd5d6`）保留不動，新建置將使用獨立新目錄。
- **既有實作與驗證證據**：
  - `adapters/fcitx5/ubuntu/prepare_source.py` 固定上游 `fcitx5-chewing` 5.1.1 (`918156ad0157da66a8fd1afff5fbcad40e38a85b`)，於乾淨副本套用獨立 `ai-chewing` addon、`conf/ai-chewing.conf` 與 `XDG_DATA_HOME/ai-chewing/userphrase.sqlite`。
  - `packaging/linux/ubuntu24/` 包含 `build_addon.sh`、`package_preview.sh`、`install-preview.py`、`test_installer.py`、`check_baseline.sh` 與 `README.md`。
  - `docs/verification/runs/RUN-20261119-UBUNTU-PREVIEW-131.md` 記錄了 C 政策核心 32 斷言、C++ 橋接 5 案例、安裝器 15 案例及合成環境測試通過；但橋接尚未接入原生前端，桌面實鍵／Wayland／X11 驗收為 `NOT_RUN`。

---

## 2. 分階段開發計畫與目前 1.3.1 對齊進度

> 目前狀態：第一批至第五批已於 `feature/ubuntu-f-hold` 實作並完成 Ubuntu 24.04.5 PRoot 與 Ubuntu 26.04.1 主機 Headless 驗證（見 [RUN-20261201-UBUNTU-PARITY-131.md](../verification/runs/RUN-20261201-UBUNTU-PARITY-131.md)）；桌面實鍵／Wayland／X11 驗收為 `NOT_RUN`。

### 第一批：原生 Fcitx5 的 F 長按與組字整合（已完成 Headless 驗證）
1. **契約對齊**：審查 `policy-core/src/f_hold.rs`、`shift_letter.rs`、`tests/f_idle_restore.rs` 與 Windows TSF patch series，整理精確狀態機與邊界條件。
2. **原生 Fcitx5 事件路徑與 Timer 整合**：
   - 未按 Shift 的 `F` 於 `keydown` 立即呈現可撤回原生預覽（中文依鍵盤配置產生注音；英文輸出 `f`），非等 `keyup` 才出字。
   - 超過設定門檻才進入分層並撤回預覽；門檻前或恰好門檻到來的其他鍵仍視為一般連打，避免事件迴圈延遲誤吞字。
   - `Shift+F` 保留英文大小寫功能，不啟動 F 分層；中文原有組字不被吞掉。
   - 進層後未實際使用命令即放開 `F`，原始字僅恢復一次；已用過分層（排除空 append、拒絕輸入、空 backspace）後就算刪到空也不補回 `F`。
   - 焦點／輸入法／模式切換、安全欄位與修飾鍵取消不跨欄位補字；timer ownership 與 `ChewingState` / `InputContext` 生命週期對齊，不記錄使用者輸入文字於日誌。
   - 活躍手勢固定其映射快照（對齊 Windows QWERTY 映射契約），分層輸出不破壞原有組字／選字內容。
3. **驗證與打包**：
   - Headless 單元測試＋原生 Fcitx5 整合測試（於 Noble PRoot 建置並執行）。
   - 於新工作目錄產出新測試包與驗證日誌，並明確列出須由使用者於桌面實鍵驗收的項目。

### 第二批：APP 自動切換規則（已完成 Headless 驗證）
- 先盤點 Wayland（KDE/GNOME/wlroots 等 Compositor 與 Fcitx5 `InputContext::program()`）及 X11 可識別之 app ID 範圍與限制。
- 接入規則比對與手動覆寫／暫停策略（不套用 Windows `.exe` 路徑假設）。

### 第三批：共用詞庫及工程詞彙（已完成 Headless 驗證）
- 整合工程詞彙管理、匯入／匯出與共用詞庫格式相容性，嚴守不動原版使用者詞庫原則。

### 第四批：Ollama 本機整合（已完成 Headless 驗證）
- 僅限本機 Loopback（`127.0.0.1:11434`），密碼欄／安全欄位停用，提供可關閉／降級機制。

### 第五批：設定介面、翻譯、圖示與更新介面（已完成實作與打包）
- 補齊 `fcitx5-chewing` 翻譯資源、圖示、原生設定頁對齊與唯讀更新檢查介面（`check_update.py`）。

> 保留邊界：不動 Windows 已驗收來源、不改 Kanata、不讀寫原版個人詞庫、不自行整合詞彙卡 v2、僅唯讀參考 Mac `AI_Bopomofo`、不安裝／重啟系統輸入法、不自行合併 `main`／推送／建立 Release。
