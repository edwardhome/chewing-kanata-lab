AI新酷音 Ubuntu 24.04 AMD64 測試更新
版本：1.4.0-dev.ubuntu.4

此版整合先前 Linux dev.ubuntu.2／3 的 F 長按、APP 規則、工程詞彙及選用 Ollama，並接入 1.4 的安全快速 F 組合與孤立 ㄑ 重入。這是測試版，桌面實鍵／Wayland／X11 尚待驗收；不是 Windows 全功能等同聲明。

安裝（由使用者操作）
1. 在壓縮包所在目錄執行 sha256sum -c SHA256SUMS.txt，解壓縮後進入包目錄。
2. Ubuntu 24.04 依賴：
   sudo apt install fcitx5 fcitx5-config-qt fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 fcitx5-frontend-qt5 libchewing3 libchewing3-data python3
3. 已裝舊預覽版者，先用舊包執行 python3 install-preview.py remove；這只移除舊註冊，保留詞庫、設定與程式庫。
4. 在新包以桌面使用者執行 python3 install-preview.py install，不要 sudo。
5. 儲存工作後自行重啟 Fcitx5，並在設定加入 AI新酷音（Ubuntu 測試版）。安裝器不替你重啟或切換輸入法框架。
6. 移除本版註冊：python3 install-preview.py remove。資料保留。要回復舊版可再用舊包註冊，切換／重啟仍由使用者操作。

本輪修正
- 雙擊純 Shift 在 AI新酷音內切換中文／英文，不切到系統 keyboard-us，因此英文模式仍可長按 F 使用數字符號層。
- 單按 Shift 不切換；Shift＋字母、Shift＋F 大小寫與 Shift＋方向鍵原有操作保留。
- 有尚未完成的組字或 F 手勢時不切換，以保留原文；先完成或明確取消組字，再雙擊 Shift。
- 功能只在 AI新酷音作用中攔截純 Shift，不改其他輸入法的單 Shift 設定。若目前在系統英文，先用原有 Ctrl＋Space／輸入法選單啟用 AI新酷音。
- GNOME／Wayland 的提示與選字框位置另外驗收；本包不以固定像素偏移補償，不宣稱安裝本模組就能修好所有應用程式的座標回報。

優先測試
- 無組字時雙擊左／右 Shift，只切換一次；再雙擊回中文。單按、長按、Shift＋字母、Shift＋方向鍵不得誤切。
- 雙擊切到引擎內英文後，短按 F 輸出 f；長按 F 超過設定門檻再按 2，輸出 @；Shift＋F 仍為大寫 F。
- F keydown 顯示可撤回 ㄑ；快速 F＋上排 2 → @、F＋R → +、F＋J → 5。
- U＝ㄧ與 M＝ㄩ在門檻內保留普通注音連打；超過門檻後仍可使用其數字映射。
- Shift＋F 保留英文大小寫；英文與非標準注音配置保持等待規則。
- 短按 F 留下 ㄑ，再按 F 不重複預覽；空手放開保留一個 ㄑ，實際輸入第一個映射符號才撤回孤立 ㄑ。其他讀音與完成中文前綴不得消失。
- 使用符號後退格刪光，放開 F 不補回 ㄑ。切換視窗、輸入法、密碼欄與 Ctrl/Alt 快捷鍵不跨欄補字。
- Shift＋字母開始英文組字，Tab/上下選擇工程候選，Enter/Space 確認；原始文字保留第一順位。內建 170 筆字母／英文／工程／化學式資料；H2O 不匹配成 H2O2。

設定與資料
- F 延遲及開關：Fcitx5 原生設定中的 AI Chewing；APP 規則與 Ollama 預設關閉。
- APP 規則：${XDG_CONFIG_HOME:-~/.config}/ai-chewing/app-rules.json，依 Fcitx5 回報的 program ID 比對，不使用 Windows exe 路徑。
- 自訂 F 映射：同目錄 f-layer.json，格式為 QWERTY VK 數字字串對單一符號，例如 {"74":"λ"}。
- 私人詞庫：
  - Ubuntu 24.04（libchewing 0.6.0 SQLite）：${XDG_DATA_HOME:-~/.local/share}/ai-chewing/userphrase.sqlite
  - Ubuntu 26.04（libchewing 0.11.0 TrieBuf）：${XDG_DATA_HOME:-~/.local/share}/ai-chewing/userphrase.dat
  - 兩者檔案格式不相容；模組會於啟動時檢查上述兩套已測發行版的後端與檔頭；已知格式不相容或無法辨識的檔頭會保留原檔並拒絕載入，不自動轉換。此檢查不是完整資料庫內容校驗；格式正確但內部損毀的檔案仍需另行診斷。
- 私人工程詞彙：同目錄 engineering-terms.user.json（version: 1，terms 陣列）。既有 engineering-terms.json 覆寫也會保留。
- 模組及內建資源：同目錄 previews/1.4.0-dev.ubuntu.4/，安裝器不覆寫私人資料。
- 本機 Ollama：須自行啟用並指定本機 GGUF 模型，限 127.0.0.1；Ctrl+Alt+Space 請求、Tab 明確採納。未連線真實 daemon 驗收；仍屬實驗功能。
- 更新檢查：python3 resources/check_update.py，只查詢 GitHub 發行資訊，不下載安裝。

游標位置測試
- 請參考 resources/CARET_SETUP.txt。可在包目錄手動執行 bash resources/test-caret-terminal.sh --x11，開啟獨立對照終端機；關閉即結束，不改永久設定。
- GNOME Kimpanel 為另外的桌面面板選項；本包不自動安裝或啟用。

平台差異與限制
- Ubuntu 24.04 使用 SQLite、26.04 使用 TrieBuf 原生詞庫；Windows 的 v4 CSV 遷移、設定頁、游標提示修正不直接套用。
- 中文候選由 libchewing 處理，英文工程候選使用獨立組字；原生中文加詞的重建讀回與無 Ctrl 控制組已做 headless 驗證；真實跨應用操作仍待驗收。
- 本次在26.04的乾淨測試詞庫不再出現 SQLite 後端載入警告；24.04 Noble 為主要建置目標。桌面體驗不以 headless 通過代替。

來源及授權
上游 fcitx/fcitx5-chewing 5.1.1，commit 918156ad0157da66a8fd1afff5fbcad40e38a85b。
LGPL-2.1-or-later；UPSTREAM-COPYING 與完整修改後對應來源 corresponding-source.tar.gz 隨附。
SHA256SUMS 涵蓋程式庫、安裝器、說明及所有資源。
