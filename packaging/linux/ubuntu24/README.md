# AI新酷音 Ubuntu 1.6.0

AI新酷音 Ubuntu AMD64 1.6.0

本版為 1.6.0 正式版：在 Shift 英文組字中輸入單一 A–Z 字母時，可選大小寫、變音字母與希臘字母；可在設定頁自行新增、刪除、排序及匯入／匯出。原文保持第一項，選取後才替換。APP 自動切換保留既有設定與程式，GNOME 共用 gnome-shell 輸入路徑的辨識問題依使用者要求暫緩，本版沒有修好該問題。本版經使用者授權正式發布；自動化測試與實機驗證範圍分列於下方。功能以 Windows 1.5.0 的功能與設定為對照。Ubuntu 26.04 提供目前引擎支援的完整打字選項；Ubuntu 24.04 使用系統舊版 libchewing，部分鍵盤、候選頻率排序和轉換引擎選項會停用。桌面外觀、繁簡轉換與游標定位交由 Fcitx5 的對應元件處理。

沿用的 GNOME 面板設定
- 在 Ubuntu 24.04／GNOME 46，安裝器選用官方 Kimpanel 83；Ubuntu 26.04／GNOME 50 選用官方 Kimpanel 92。
- 面板套件、原始碼與授權已隨包附上，安裝期間不需要上網下載面板。
- 一般 install 指令會一起安裝與啟用面板，不需要另外安裝擴充套件。已有相容 Kimpanel 時保留原檔；不覆寫不相容版本、不解除桌面的全域擴充套件限制。
- 新面板通常需要「儲存工作 → 登出 Ubuntu → 再登入」才生效。關閉終端機、重新開啟應用程式或只重啟 Fcitx 都不等於重新登入。
- 安裝器不替你登出、不重啟 GNOME/Fcitx；其他桌面與未支援 GNOME 版本保留原面板並明確提示。
- 已裝 1.5.0 而只想補面板者，可在本包執行 python3 install-preview.py panel，原有輸入法註冊不變。
- 要明確略過面板：python3 install-preview.py install --skip-desktop-panel。
- 移除 AI新酷音會保留共用 Kimpanel。要回復原候選面板：gnome-extensions disable kimpanel@kde.org。

安裝位置與入口
程式安裝到目前使用者的 ~/.local/share/ai-chewing/previews/1.6.0/。
previews 是沿用的版本檔案存放目錄名稱，不代表本包是測試版。1.6.0 為正式版，舊版檔案會保留。
安裝後在應用程式選單搜尋「AI新酷音設定」，即可調整注音鍵盤、圖形 F 分層、APP 規則、快捷鍵與詞庫。也可從 Fcitx5 的 AI新酷音設定頁按「開啟完整設定（APP／F 分層／詞庫）」。
原生打字設定存在 ~/.config/fcitx5/conf/ai-chewing.conf；F／APP／快捷鍵附加設定存在 ~/.config/ai-chewing/；私人資料存在 ~/.local/share/ai-chewing/。若自行指定 XDG 路徑，使用該路徑。

安裝（由使用者操作；不要用 sudo 執行安裝器）
1. 在下載目錄驗證：sha256sum -c SHA256SUMS.txt
2. 解壓縮 tar.gz，進入 AI-Chewing-Ubuntu24.04-amd64-1.6.0 目錄。檔名表示 Noble 相容建置，同一份程式也測試於 Ubuntu 26.04。
3. 安裝所需系統元件：
   sudo apt install fcitx5 fcitx5-config-qt fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 fcitx5-frontend-qt5 fcitx5-module-chttrans libchewing3 libchewing3-data python3 python3-gi gir1.2-gtk-3.0 fonts-noto-cjk
4. 先檢查新包：python3 install-preview.py check
   check 只核對完整性與 GTK 依賴，不註冊、不重啟輸入法。
5. 在新包目錄直接執行：python3 install-preview.py install
   安裝器會驗證現有 AI新酷音註冊與原包，保存精確備份後直接升級。請保留舊版註冊，無須先 remove；驗證或更新失敗會保留／回復舊註冊。其他程式或自訂修改的檔案會拒絕覆寫。
6. 確認終端機出現「已升級」或「已安裝」訊息及版本號。check 成功只代表包檢查通過，並不代表目前桌面已載入新版。
7. 若顯示面板需重新登入，請先儲存工作，登出 Ubuntu 再登入；否則可自行重新啟動 Fcitx5。在 Fcitx5 設定加入並選取「AI新酷音（Ubuntu）」；一般「新酷音」是另一個輸入法項目。
8. 開啟「AI新酷音設定」。如果原本注音鍵位錯位，將注音鍵盤選為「標準注音（大千）」並按套用。先前的倚天等設定會保留，不會被安裝器偷偷改寫。
9. 要移除本版註冊：python3 install-preview.py remove。需要回復時，以本包移除本版註冊，再用保留的舊包重新安裝；私人資料仍保留。註冊備份另在 ~/.local/share/ai-chewing/registration-backups/。

主要功能
- 可自行維護 A–Z 字母候選：到「字母候選」頁編輯並按「儲存字母候選」。使用注音模式的 Shift＋字母組字，例如 Shift+A → Tab 選 a／Å／α → Enter；第二個字母開始回到一般英文詞彙候選。純英文直輸保持不變。Tab／上下方向鍵可循環全部候選，畫面顯示目前選取的頁面；詳見 resources/LETTER_VARIANTS.txt。
- 標準／許氏／倚天及其他原生注音鍵盤；英文可獨立選擇 Dvorak、Carpalx、Colemak、Colemak-DH、Workman。
- 雙擊純 Shift 在 AI新酷音內切換中英文；單 Shift 不切離輸入法。英文模式仍保留 F 長按數字／符號層。Shift+F 為大寫 F。
- Shift+字母開始英文組字後，放開 Shift 再長按 F，可接續輸入數字與符號；放開 F 後仍保留組字，可用 Enter／空白確認。短按 Shift+F 仍為大寫 F。F 層退格只刪除本次符號，使用後刪空不補 f，自訂 Unicode 符號可完整刪除。
- F 圖形鍵盤可逐鍵修改、清空回原鍵、恢復預設；48 個按鍵與 Windows 預設映射對齊。
- 標準注音的安全快速 F 組合、U/M 延遲、可撤回 ㄑ 預覽及孤立 ㄑ 重入保留。
- APP 預設英文：預設涵蓋 Ghostty、Ptyxis、GNOME Terminal、Console 與 Files。「應用程式」頁可直接新增終端機／檔案總管規則，搜尋應用程式，並新增／移除或變更模式。同一 APP 的不同識別名稱一起維護，避免改到未使用的一列。辨識依 Fcitx5 回報的程式 ID，未回報 ID 的程式不猜測切換。目前 WorkstationY 的 GNOME／Wayland 共用 gnome-shell ID，使 APP 自動切換無法生效，依使用者要求暫緩處理；設定維護功能保留。
- 打字設定含選字方向／選字鍵／每頁數量、Esc、全半形、Caps Lock、雙 Shift、首字母判定時間、自動學習、候選通知等。Caps Lock 模式優先，未完成注音／F 手勢不因模式切換丟字。
- Windows 同源 50,000 筆英文詞庫、170 筆工程資源，原文列在候選第一順位；中文模式以 Shift+字母開始英文組字，常用英文至少輸入兩個字母才查詢。直接英文模式保留原鍵透傳，不提供英文補全。工程詞彙可新增、編輯、匯入／匯出。
- 工程交換支援 Windows JSON／TSV，保留中文別名；無法無損轉換的 Linux 舊分組可使用 Linux JSON 備份。
- 管理詞庫支援 Windows SQLite／JSON、衝突預覽、明確採納、啟停與回復。這份管理詞庫與原生私人詞庫分開。
- 中文候選維持 Windows 1.5.0 的原生候選路徑；管理詞庫的中文與中文別名供管理／交換，不直接插入原生中文候選。
- 自訂快捷鍵：輸入文字、繁簡轉換、標準／許氏切換、原生候選忘詞；見 resources/SHORTCUTS.txt。
- 選用本機 Ollama 預設關閉，限 127.0.0.1；不自動下載模型，不傳送已提交文字。真實模型連線未驗收。
- 預設繁簡輸出透過 Fcitx chttrans 設定，只調整 AI新酷音；其他輸入法保留。
- 安全恢復中文為 30 秒有效的一次性要求；回到可編輯欄位，沒有組字、F 手勢或修飾鍵，且 Caps Lock 沒有鎖定英文時才執行，不強制清除原文或重啟輸入法。
- 手動更新檢查比較 Linux 正式版本並提供下載連結，不自動下載或安裝。

資料保護
Ubuntu 24.04 原生私人詞庫使用 userphrase.sqlite；26.04 使用 userphrase.dat。兩種格式不互相轉換。已知不相容或無法辨識的檔頭會拒載並保留原檔；這不是完整損毀校驗。
設定儲存保留備份，偵測其他視窗修改時拒絕覆寫。安裝／移除不碰私人詞庫、不修改 Kanata、不替你重新啟動輸入法。

桌面驗收與限制
自動化測試包含實際引擎與雙版本 libchewing、隔離設定頁、D-Bus 設定與安裝器。WorkstationY 的 Ubuntu 26.04／GNOME 50／Wayland／150% 縮放已由使用者確認：啟用 Kimpanel 92 後，原本程式的選字框正常，並實測 Å、SiO₂。這是指定桌面的實測，不代表所有應用、所有螢幕縮放與 GNOME 46 均實測通過；真實 Ollama 仍為 NOT_RUN。
候選外觀在「Fcitx 候選外觀」調整；使用 GNOME Kimpanel 時由面板控制。沒有把 Windows TSF 的視窗色彩／像素設定假裝成 Linux 可用功能。
選字框與切換提示位置由應用、Fcitx 前端及桌面面板共同回報。本版已把指定 GNOME 版本的 Kimpanel 設定納入安裝；其他環境仍應實際確認位置。請參考 resources/CARET_SETUP.txt。
先前 1.5.2-dev.ubuntu.1 已由使用者確認設定入口與整體操作可用，APP 自動切換仍失效。本版使用與 1.6.0-dev.ubuntu.1 相同的原生引擎及字母候選邏輯；使用者已授權正式發布，但未逐項回報新功能的實體鍵盤驗證，相關項目仍列 NOT_RUN。
安裝後優先確認：單字母 A／L 候選、編輯排序後儲存與重新開啟、接續普通英文仍保留原文，以及既有標準注音「測試」、雙 Shift、英文 F 層與選字位置。GNOME 的 APP 自動切換為已知待修項目。

來源與授權
上游 fcitx/fcitx5-chewing 5.1.1，commit 918156ad0157da66a8fd1afff5fbcad40e38a85b。
LGPL-2.1-or-later；UPSTREAM-COPYING 與修改後對應來源 corresponding-source.tar.gz 隨附。
英文詞庫與布局資料的原始授權／來源聲明位於 resources/common-english/ 及 resources/XKEYBOARD-CONFIG-COPYRIGHT.txt。
SHA256SUMS 涵蓋程式庫、安裝器、說明與所有資源。resources/BUILD_COMMIT 記錄封裝來源提交。

Kimpanel 授權與來源：resources/kimpanel/COPYING、NOTICE.txt、manifest.json 及 source-83.tar.gz／source-92.tar.gz。官方 zip 保持原樣，與本輸入引擎分別授權。
