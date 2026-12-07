AI新酷音 Ubuntu 1.6.0 正式版，支援 Ubuntu 24.04／26.04 AMD64。

本版把字母候選做成可自行維護的設定：注音模式按 Shift+A，可選 a、Å、α；Shift+L 可選 l、Λ、λ。A–Z 全部提供預設表，原始輸入固定第一項，選取後才替換；繼續打第二個字母回到一般英文詞彙。

## 新增與修正

- 「字母候選」頁可新增、編輯、移除、排序、還原及匯入／匯出 JSON。Unicode 名稱與碼點可區分相似字元；按「儲存字母候選」生效。
- 保留 50,000 筆英文與 170 筆工程資源、雙 Shift 切換、可選圖形 F 分層鍵盤。
- 修正 Shift＋字母開始英文組字後，放開 Shift 再長按 F 無法進層；保留原文、Shift＋F 大寫與 Unicode 符號編輯。
- 修正舊版升級註冊流程及完整設定入口；APP 規則可新增終端機／檔案總管。
- 自訂字母表、其他設定與私人詞庫在升級時保留，既有檔案修改有備份及衝突檢查。

## 下載與安裝

下載 AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz 與 SHA256SUMS.txt，放在同一資料夾：

~~~bash
sha256sum -c SHA256SUMS.txt
tar -xzf AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz
cd AI-Chewing-Ubuntu24.04-amd64-1.6.0
python3 install-preview.py check
python3 install-preview.py install
~~~

已有舊版請直接升級，無須先 remove；不要用 sudo 執行安裝器。新環境依賴套件見包內 README.txt。
安裝後存檔並自行重啟 Fcitx5；首次安裝 GNOME Kimpanel 時需登出／登入，再選「AI新酷音（Ubuntu）」。
在應用程式選單搜尋「AI新酷音設定」，即可維護字母候選及 F 分層。

程式裝在 ~/.local/share/ai-chewing/previews/1.6.0/；previews 是沿用的資料夾名稱，這份為正式版。
使用者字母表通常位於 ~/.config/ai-chewing/letter-variants.json，可從設定頁匯出備份。

## 已知限制與驗證範圍

- GNOME／Wayland 共用 gnome-shell 程式識別時，APP 自動切換仍無法生效；依使用者決定保留設定、暫緩修正。
- 直接英文模式仍直接輸入；字母候選及英文補全使用注音模式的 Shift＋字母英文組字。
- Ubuntu 24.04 舊版 libchewing 不提供的鍵盤及排序選項會停用；24.04 SQLite／26.04 TrieBuf 私人詞庫不互轉。
- 使用與 1.6.0-dev.ubuntu.1 完全相同的已測原生引擎。Noble24.04／host26.04 各 34 組核心回歸；字母 native 單元各 99、含 GUI 儲存同 bytes 的 pipeline 各 77；GTK 與私有 D-Bus 已驗證。
- 正式版安裝包另驗證兩環境升級／保留設定。發布授權不代表所有桌面、實體鍵盤或真實 Ollama 均已實測；新字母功能逐項實體鍵盤驗證與真實 Ollama 仍 NOT_RUN。

此 Release 僅更新 Linux。包含上游授權、對應來源與 SHA256，安裝／重新啟動由使用者執行。
