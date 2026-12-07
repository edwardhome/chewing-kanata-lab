# AI新酷音 Linux 安裝與升級

更新時間：2026-12-07T13:36:35+08:00

目前版本為 Ubuntu AMD64 **1.6.0**。下載 [Linux 正式版](https://github.com/edwardhome/chewing-kanata-lab/releases/tag/ubuntu-v1.6.0) 的 tar.gz 與 SHA256SUMS.txt，放在同一資料夾。
檔名 Ubuntu24.04 表示 Noble 相容建置；同一份引擎也在 Ubuntu 26.04 回歸。不是 .deb，也不必自行編譯。

## 安裝

在下載目錄執行：
~~~bash
sha256sum -c SHA256SUMS.txt
tar -xzf AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz
cd AI-Chewing-Ubuntu24.04-amd64-1.6.0
python3 install-preview.py check
python3 install-preview.py install
~~~

安裝器以目前使用者身分執行，**不要在 python3 安裝指令前加 sudo**。
新環境所需套件、面板設定及所有步驟見[完整說明](../../packaging/linux/ubuntu24/README.md)。
安裝完成後先儲存工作，再自行重啟 Fcitx5 或登出／登入。
Fcitx5 中請選「AI新酷音（Ubuntu）」；一般「新酷音」是另一項。

程式位於 ~/.local/share/ai-chewing/previews/1.6.0/；previews 是沿用的資料夾名稱，1.6.0 本身是正式版。
應用程式選單搜尋「AI新酷音設定」；也可從 Fcitx5 的 AI新酷音設定進入完整設定頁。

## 從舊版升級

直接使用新包執行 install，**無須先移除舊版**。
安裝器核對既有註冊，保存備份後升級；衝突或驗證失敗會顯示原因並保留／回復舊註冊。
使用者設定、字母候選表與私人詞庫保留。舊版程式目錄保留，方便回復。
check 通過不代表現用程序已載入新版。

## 自行維護字母候選

「AI新酷音設定」→「字母候選」→ 選 A–Z → 新增／編輯／排序 →「儲存字母候選」。
可匯出／匯入 JSON 備份；個人檔位於 ~/.config/ai-chewing/letter-variants.json，設定 XDG_CONFIG_HOME 時使用該路徑。
注音模式按 Shift＋A，Tab／上下鍵選 a、Å、α，Enter 確認。原文固定第一項，續打第二個字母回到普通英文詞彙；純英文模式仍直接輸入。

## 移除與回復

在目前版本包目錄執行 python3 install-preview.py remove，僅移除本版註冊，不刪除私人資料。
要回復舊版，完成移除後使用保留的舊包安裝，再自行重新啟動 Fcitx5。
不要直接刪除系統或使用者的 Fcitx addon 目錄。
共用 Kimpanel 保留；詳細回復步驟見完整說明。

GNOME／Wayland 共用 gnome-shell 程式識別的路徑，目前無法自動依 APP 切換中英文；規則設定保留，修正暫緩。
