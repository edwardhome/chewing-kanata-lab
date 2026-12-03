# Chewing × Kanata × Context-Aware AI IME
# 代理不可破壞行為準則 (Agent Inviolable Rules)

> 文件代號：CKAI-AGENTS-001  
> 適用對象：所有參與本專案之 AI Agent 與人類開發者

---

## 1. 絕對不可破壞事項 (Strictly Inviolable)

1. **不可覆寫使用者原始 Kanata 配置**：
   - 基準檔案：[`config/kanata.original.kbd`](config/kanata.original.kbd) 與 [`docs/source/kanata.original.kbd`](docs/source/kanata.original.kbd)
   - 嚴禁變更該檔案內容；任何對鍵位之建議改動僅能以 `kanata.proposed.kbd` 呈現。
2. **不可破壞系統現存之正式新酷音輸入法**：
   - Windows TSF 模組必須使用獨立 GUID、獨立 ProgID 與 `%APPDATA%\ChewingDev` 目錄。
   - Linux Fcitx5 模組必須使用獨立 Addon 名稱與用戶目錄前綴 (`~/.local`)，嚴禁 `sudo make install` 覆蓋 `/usr`。
3. **不可破壞使用者個人詞庫與歷史資料**：
   - 絕不讀取、變更或覆寫 `%APPDATA%\Chewing\userphrase.sqlite` 或 Linux 既有個人詞庫。
4. **不可偽造驗證與測試結果**：
   - 未在實體環境實際執行編譯與測試之項目，狀態一律為 `NOT_RUN` 或 `BLOCKED`，嚴禁標註 `PASS`。
   - 正式測試日誌一律獨立存放於 `docs/verification/runs/`，不混入架構與研究文件。
5. **不可將未經授權之打字資料送往外部**：
   - 零雲端依賴；AI Reranker 預設關閉且僅允許本機 Loopback (`127.0.0.1:11434`)。
   - 密碼欄、安全桌面與敏感視窗一律停用 AI 與政策攔截。


## Windows 共用工作目錄

- 使用者指定 `C:\Users\Defu\Documents\gis-code\chewing-kanata-lab` 為 Codex 與 Agy 的共用 Windows 開發目錄；不再於 `ckai-codex` 或 `ckai-package-source` 啟動新的修改，那些目錄只保留歷史建置與驗證。
- 共用目錄中的分支切換、提交與同一檔案修改必須先協調；不得在另一代理編輯時切換工作樹。當前分工與來源見 `docs/development/SHARED_WINDOWS_WORKSPACE.md`。
- `upstream/windows-chewing-tsf` 與 `upstream/windows-chewing-preferences` 是獨立 Git 儲存庫；對齊各自 patch series，不要僅更新外層就宣稱完成同步。
- 原生設定頁含 F 延遲滑桿。舊 Explorer 載入舊 DLL 時仍可能開啟舊設定頁；先核對模組路徑，不要覆寫舊版套件或強制終止使用者應用。

## 開發完成後的交接規則

- 指定 Windows 共用目錄每次開發完成後必須回到 `main`，並確認工作樹乾淨，方便使用者與下一位接手者。Codex 與 AGY 都必須遵守。
- 開發中仍使用隔離分支；未合併成果先提交保存在對應分支。回到 main 不代表授權合併、推送或發布。
- 切換前先確認其他代理已停止編輯；不得用 reset --hard、git clean 或刪除未提交／未追蹤檔案來製造乾淨狀態。既有檔案須先可恢復保存並核對；不能安全保存時如實回報。
- 交接時回報主線狀態、保留成果分支／提交與備份位置；巢狀儲存庫分別核對，不將歷史上游 main 當成已驗收產品來源而任意切換。

## 版本命名與正式交付

- 使用者指定採用 `X.Y.Z`：X 為架構調整或重大功能世代；Y 為新增功能或既有功能的根本行為改變；Z 為 Bug 修復、小細節修改或 UI 特化。
- 例：1.2.3 的修錯升為 1.2.4；新功能升為 1.3.0；重大改版升為 2.0.0。使用者明確指定版本號時優先遵守，不自行重寫既有 Tag／Release。
- Windows 與 Mac 使用各自版本序列，只對齊規則，不對齊版本數字。
- 需要使用者介入操作或實機驗證的交付使用測試後綴；完成驗收、提供朋友下載的正式版使用無後綴版本號。
- 2026-11-10 使用者明確指定本輪 Windows 目標為 1.1.2，並授權驗收無問題後推送 GitHub 與建立 Release；這不代表可以略過測試或把尚待實機驗證標成通過。

- 2026-11-12 使用者在 Zbook 實機確認搜尋修正成功，明確授權整合並發布正式 Windows `1.1.5`。此版本優先於 `1.2.0-preview.search.*` 測試序列；不可把搜尋驗收擴張為所有功能均重新實測。

## WorkstationY 開發位置

- 所有Linux專案來源、工作樹、建置、測試暫存、日誌與交付都放在 `/home/defu/Documents/project` 下，不在家目錄根層新增工作檔案。
- Ubuntu建置環境目前為 `/home/defu/Documents/project/ckai-ubuntu24-build`；共享repo仍為 `/home/defu/Documents/project/chewing-kanata-lab`。
- 路徑失效先查使用者是否搬移，保留既有資料與變更，不直接當作刪除或另行重建。遵守上層 `Project/AGENTS.md`。
