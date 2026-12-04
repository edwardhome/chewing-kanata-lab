# AI新酷音 Ubuntu AMD64 測試版

目前候選版本：**1.4.0-dev.ubuntu.4**。沿用已驗證的 dev.ubuntu.3 詞庫保護與 F 行為，修正雙 Shift 中英文切換。此版為本機測試交付，不代表已建立 GitHub Release。

## 本輪行為

- AI新酷音作用中，雙擊純 Shift 在引擎內切換中英文；英文模式仍支援 F 長按數字符號層。
- 單 Shift 不切離 AI新酷音；其他輸入法與全局快捷鍵設定不改寫。
- Shift＋字母、Shift＋F 大小寫與 Shift＋方向鍵操作保留；修飾組合、重複鍵、焦點改變不接續前一次手勢。
- 組字中或 F 手勢進行中不切換，保留原文；先完成或明確取消組字後再切換。
- 切換提示與選字框沿用 Fcitx 面板。GNOME／Wayland 的游標位置問題依桌面／終端機協定處理，不在引擎加固定偏移。

## 安裝與回復

請依包內 README.txt 操作；安裝由使用者執行。先核對 SHA256，使用舊包移除舊註冊，再用新包以一般桌面使用者安裝；安裝器保留個人詞庫與設定，不自動重啟 Fcitx。保留舊包，可重新註冊回復。

目前系統英文 keyboard-us 與 AI新酷音內部英文是不同模式：先啟用 AI新酷音，再以雙 Shift 切換，才會保留 F 層。

## 既有功能與資料保護

保留 F 可撤回預覽、標準注音安全快速 F 組合、U/M 延遲、孤立 ㄑ 重入、170 筆工程資源、APP 規則與選用本機 Ollama。原始文字優先；不清除不相關讀音或私人資料。

- Ubuntu 24.04 libchewing 0.6.0：SQLite userphrase.sqlite。
- Ubuntu 26.04 libchewing 0.11.0：TrieBuf userphrase.dat。
- 兩者不自動遷移；已知後端／檔頭不相容會拒載並保留原檔。檔頭檢查不是全面資料庫損毀校驗。
- 個人資料位於 XDG_DATA_HOME 下的 ai-chewing；版本產物位於 previews 對應目錄。既有私人詞庫、工程詞彙與 Kanata 不變更。

## 平台與驗收

主要建置目標是 Ubuntu 24.04 AMD64，使用既有 Noble PRoot；WorkstationY 實體主機為 Ubuntu 26.04。自動化測試與使用者桌面／實體鍵盤驗收分開記錄。尚未完成使用者驗收前，不宣稱 Wayland/X11 游標位置已修復或與 Windows 全功能對等。

測試與封裝入口仍為 test_headless.sh、package_preview.sh、test_installer.py，所有輸出使用新的隔離目錄，保留之前已交付測試包。完整修改後上游來源與 LGPL 授權隨包提供。
