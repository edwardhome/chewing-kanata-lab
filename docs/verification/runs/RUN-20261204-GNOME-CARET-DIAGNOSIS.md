# GNOME Wayland 選字框與模式提示定位診斷

本報告只區分已查證環境與待實機確認的原因。沒有安裝擴充套件、改動目前 Fcitx／GNOME 設定、啟動 GUI、重啟服務或記錄輸入文字。

## 已查證

- WorkstationY：GNOME Shell 50.1／Wayland。
- Fcitx5 5.1.19-1；Fcitx5 GTK4 frontend 5.1.6-1。
- Ptyxis 50.1-1ubuntu2；GTK 4.22.4+ds-0ubuntu0.2。
- GTK4 library 提供 X11 與 Wayland backend symbol，XWayland 已存在。
- 作用中 Ptyxis 環境未設 GTK_IM_MODULE，XMODIFIERS 為 @im=ibus、QT_IM_MODULE 為 ibus。這些值本身不能證明所有 GTK input context 的實際路由。
- 程序已載入 Fcitx／IBus GTK4 module，但載入 library 也不等於選用了該 frontend。
- GNOME 啟用的 extensions 只有 ding、ubuntu-dock、tiling-assistant；沒有 Kimpanel，gnome-extensions list 亦未列出。
- GNOME XSettings overrides 為空。
- 當前引擎仍從 previews/1.4.0-dev.ubuntu.1/libai-chewing.so 載入；目錄名稱不足以證明二進位就是原發布dev1。
- 新酷音 adapter 交由 Fcitx InputPanel 畫候選框，未發現自行設定絕對座標／固定偏移。
- 目前 apt 索引查無 gnome-shell-extension-kimpanel；gnome-shell-extension-manager candidate 0.6.5-1，尚未安裝。沒有執行 apt update/install。

## 判斷及未驗證範圍

高度懷疑 GNOME Wayland 的 frontend／面板定位整合，而非注音組字引擎的固定 offset。這仍是推論，沒有擷取使用者實際候選框座標，不能宣稱已證明根因或修好。

同版 Ubuntu26.04／Fcitx5.1.19 的上游 issue1672 已描述 Wayland／IBus／XCB候選框錯位；維護者建議使用 Kimpanel。不能把該使用者的 WeChat 個案當成此機 Ptyxis 已重現的證據。

不要在 AI Chewing 強行減固定像素。否則可能僅對某個視窗位置／縮放看似有效，移動視窗後再錯。

## 先作可逆的終端機對照

在 WorkstationY 的桌面終端機執行：

    bash /home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-diagnostics/test-caret-terminal.sh --x11

這會開啟單獨的 Ptyxis，僅對新程序指定 XWayland 與 Fcitx GTK4 module；沒有永久設定變更。請在新視窗與原視窗各做：

1. 在上、中、下方不同列輸入測試文字，開候選框。
2. 移動視窗，重複輸入；確認候選框跟著文字插入游標，不是滑鼠游標。
3. 若有多螢幕，拖到另一螢幕再試。
4. 切換中英文，確認小提示也靠近游標。

驗收時只需回覆候選框是否跟隨／還是偏移，不需要提供私人輸入文字。關閉新測試視窗即恢復原有使用方式。

若 XWayland 正常，可將它作為此終端機的暫時入口；這不能宣稱所有 Wayland 程式都已修好。
可選第二個對照為 --wayland-fcitx：保留 Wayland，強制 GTK4 Fcitx frontend；同樣只改新程序環境。兩種模式均未替使用者啟動。

## GNOME Wayland 持久方案：Kimpanel

官方 GNOME Extensions 的 Input Method Panel 是 Fcitx 維護者提供的 Kimpanel：
https://extensions.gnome.org/extension/261/kimpanel/

目前官方 API 為 Shell50 選出 v92，UUID kimpanel@kde.org，metadata 支援48／49／50。不可拿最新 v94（僅51）取代。本目錄已下載官方v92zip並核對metadata與SHA256，沒有安裝；詳見 kimpanel-package.json。

使用者決定採用後，在 WorkstationY 終端機逐步執行：

    gnome-extensions install /home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-diagnostics/kimpanel-v92.shell-extension.zip

不使用 --force，以免覆寫既有安裝。若系統已安裝相同 UUID，先查 gnome-extensions info kimpanel@kde.org，不重覆覆寫。

安裝後先儲存工作，再由使用者登出並登入 GNOME Wayland；此步驟會結束目前桌面程式。不要以 Alt+F2 的 r 嘗試重啟 Wayland Shell。重新登入後執行：

    gnome-extensions enable kimpanel@kde.org
    gnome-extensions info kimpanel@kde.org

若顯示不相容或錯誤，保留錯誤並停用，不跳過版本相容性檢查、不改全域版本檢查設定。

還原：

    gnome-extensions disable kimpanel@kde.org

若確認不再需要，再由使用者執行 gnome-extensions uninstall kimpanel@kde.org。原本其他 extensions 和 Fcitx 設定不需重設。Kimpanel 會接管目前使用者的 Fcitx 面板顯示，可能影響所有使用該面板的輸入法，不只 AI Chewing；它不遷移或修改私人詞庫。停用後 Fcitx 應回退到既有 classicui，但此桌面回退行為尚待實機驗收。

安裝啟用後仍需原生 Wayland Ptyxis、其他應用、多視窗／螢幕的實機測試。Kimpanel 不是 Shift 手勢修正，亦不保證解決每個客戶端不回報游標座標的問題。

## 驗證結果

- bash -n：PASS。
- --check 實際檢查 Ptyxis／GTK4 Fcitx module：PASS。
- 下載官方擴充套件zip、UUID／version／Shell50 metadata核對：PASS。
- ZIP全部路徑無絕對路徑、parent traversal、symlink或重複項目，CRC核對：PASS。
- 新視窗／候選框／模式提示／跨螢幕／實體鍵盤：NOT_RUN。
- Kimpanel安裝與啟用：NOT_RUN。

## 一手參考資料

- Fcitx Wayland 官方說明：https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland
- 上游Issue與維護者建議：https://github.com/fcitx/fcitx5/issues/1672
- GNOME Extensions相容版本：https://extensions.gnome.org/extension/261/kimpanel/

更新時間：2026-12-04T14:58:55+08:00
