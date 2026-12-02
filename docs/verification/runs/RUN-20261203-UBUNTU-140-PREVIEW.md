# Ubuntu 1.4.0-dev.ubuntu.1 測試更新

更新時間：2026-12-03T01:23:09+08:00

使用者明確授權直接發布 Linux／Ubuntu 最近的測試更新並追上 1.4.0。本版整合先前 Linux dev.ubuntu.2／3，再移植 1.4 的 F 快速組合與孤立 ㄑ 契約；使用測試後綴，不宣稱桌面驗收或 Windows 全功能等同。沒有安裝／重啟使用者輸入法，沒有修改 Kanata、私人詞庫、Windows／Mac 來源或合併 main。

## 來源與套件

- Linux 功能來源：`7f1bc5b1b1bb26601e2ad856377a6c89f9745212`，分支 `feature/ubuntu-1.4.0-preview`，自 `64791f2d40190bbf1a280f8b5e5de81619418f5a` 隔離開發。
- F 契約參考 Windows `fix/windows-f-reentry-140-dev2@4b2d49a` 的 1.4.0-dev.1／2 文件及政策核心；170 筆公開目錄取自同一來源。不讀取私人詞庫作為內建資料。
- 固定上游 `fcitx5-chewing` 5.1.1：`918156ad0157da66a8fd1afff5fbcad40e38a85b`。修改後完整上游來源與 LGPL 授權隨包附上。
- 產物：`AI-Chewing-Ubuntu24.04-amd64-1.4.0-dev.ubuntu.1.tar.gz`。
- SHA-256：`41f3644cd6078116f6ee8b9894f4256b5f2bd3a1cdadfd4791af2cade065adc0`。
- 建置及成功驗證目錄：WorkstationY `/home/defu/ckai-ubuntu24-build/work/ubuntu140-test-oD9dniQG/`，發布候選位於 `package-final/`。
- 本次採一個累積測試更新，既有 dev.ubuntu.1、2、3 包保留，不重寫舊版資產。

## 變更行為

1. 標準注音中文模式，F 仍按住且沒有修飾鍵／英文組字時，已映射非衝突鍵可提前進層。上排 2 → @，R → +，J → 5；U／M 保護注音連打。英文、非標準配置、Shift＋F 維持原規則。
2. 僅重用引擎實際孤立 ㄑ，第二次 F 不疊第二個 ㄑ；空手放開不重播。第一個接受的映射符號才透過 libchewing Backspace 撤回該讀音，保存完成中文前綴與游標。非孤立音節不清除；刪除或取消不復活讀音。
3. 活躍 F 手勢保留 keydown 時的映射快照；實際使用歷史不因 Enter 清空符號緩衝而遺失。
4. 170 筆工程／英文／字母／化學式候選，原文字串優先，materials 類別的含數字輸入採精確匹配，避免 H2O 匹配 H2O2。
5. 安裝器將內建目錄、翻譯、圖示、更新工具放入本版專屬目錄，資源全部納入 SHA256SUMS。模組以自身路徑載入資源；私人詞彙覆寫檔保留。
6. Ollama 後台結果改由 Fcitx EventDispatcher 回到事件執行緒，單一請求在途，回覆核對引擎與輸入上下文壽命／世代。Tab 採納以正確順序提交原文＋後綴，不再先輸出後綴。仍預設關閉，只允許本機模型。

## 實際驗證

Ubuntu 24.04.5 Noble PRoot：GCC 13.3.0、CMake 3.28.3、Ninja 1.11.1、Fcitx5Core 5.1.7、libchewing 0.6.0。主機 Ubuntu 26.04.1 僅承載 PRoot 並另跑 runtime 相容性測試，不能稱原生 24.04 桌面。

| 項目 | 結果與數量 |
| --- | --- |
| Noble Release addon 建置及 staging | PASS；無系統安裝 |
| C++ 契約測試 | 16 組通過：F 8、APP 3、工程詞彙 3、Ollama 2 |
| 原 F-hold E2E | 10 項通過 |
| 新 1.4 F／詞彙 E2E | 24 項通過 |
| 功能 E2E | 4 項通過：APP 模式、工程詞彙、本機 mock Ollama 原文＋後綴、自訂 F 映射 |
| Ollama 延遲回覆 | 4 項通過：引擎銷毀、上下文銷毀、文字編輯、焦點離開 |
| 真正封裝的 shared module | PASS；由 dlopen＋Fcitx factory 載入，確認快速 F、170 筆目錄中的化學式、隔離資料路徑 |
| 26.04 runtime | 上述 10＋24＋4＋4 項及真實封裝模組檢查均通過；保留以下訊息限制 |
| 安裝器 | 主機非 root 19 項、Noble PRoot 非 root 19 項，均通過；只操作臨時 bundle／HOME／合成資料 |
| Python／Shell 與公開目錄 | 語法檢查通過、170 筆數量確認 |

C++ 測試啟用斷言，E2E 使用與 Release 模組同一批編譯物件；封裝檢查另外載入實際 `.so`，不是只測試替身。沒有把 16 組契約測試與 E2E 案例混成一個宣稱，也不將兩個平台的重複案例計為新的獨立情境。

正式日誌存於 [ubuntu-140-preview-20261203](ubuntu-140-preview-20261203/)，清單雜湊見同目錄 `SHA256SUMS.txt`。

首次新版建置因 gettext 路徑的 C++ 字串介面不符中止，修正後重新完整建置；首次封裝誤用上游尚未生成的圖示別名，改從已驗證 staging 取用。封裝模組測試初次因 harness 的 AddonManager 指標參數不符中止，修正後載入真正模組通過。失敗版本未發布。

## 限制與平台差異

- Ubuntu 26.04 libchewing 0.11 合成測試仍出現 `Failed to load user dict: other error`，發生於獨立測試環境。所有斷言通過；根因未在本輪消除，不能宣稱完全無警告或私人資料已驗收。
- 桌面實鍵、X11／Wayland、候選窗及跨應用行為、原生 24.04 桌面、真實 Ollama daemon：`NOT_RUN`，由使用者自行安裝驗收。
- Linux 使用 libchewing SQLite 與 Fcitx5 原生設定，沒有移植 Windows v4 CSV 遷移、Windows 設定頁或 Windows 游標提示修正。原生中文加詞持久化尚須 Linux 專項驗收。
- 這輪沒有執行 Rust 政策核心（本機未提供 cargo）；Linux 產品未連結 Rust 核心，公開目錄由 Linux 載入與候選測試直接驗證。
- 既有 WorkstationY AGY 程序未接收新派工或被停止。共用目錄維持 `feature/ubuntu-f-hold@64791f2`；本次修改及發布來源在獨立分支。

## 重現入口

`packaging/linux/ubuntu24/test_headless.sh` 從固定上游乾淨副本建置並執行隔離測試；`package_preview.sh` 接收已測建置、生成來源及新輸出目錄；`test_installer.py` 以非 root 檢查包。桌面安裝步驟及優先驗收項目見 `packaging/linux/ubuntu24/PREVIEW_README.txt`。
