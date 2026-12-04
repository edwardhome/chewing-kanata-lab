# Ubuntu 1.5.1：GNOME 候選面板安裝整合

更新時間：2026-12-04T19:04:07+08:00

## 實機回饋與範圍

使用者在WorkstationY的Ubuntu26.04、GNOME50.1、Wayland、150%縮放回報所有受測程式候選框偏移。獨立X11＋Fcitx GTK4終端機對照後回報位置正常。經使用者授權安裝Kimpanel92、保存啟用設定、由使用者登出登入後，已查得Enabled: Yes／State: ACTIVE；使用者回報「測試 Å SiO₂ 讚啦」，並授權納入安裝、推送與正式發布。

此回饋屬指定環境實測，不等於GNOME46、所有應用與所有縮放均有實體驗收。此次封裝沒有重裝使用者的輸入法，沒有變更私人詞庫、Kanata或其他桌面設定。

## 安裝流程

- install在GNOME46自動選官方Kimpanel83，GNOME50選92，離線套件隨包提供。
- 既有相容版本保留原檔；既有不相容版本、符號連結、全域或個別桌面政策限制會保留並拒絕覆寫／繞過。
- 啟用時合併目前enabled-extensions，保留其他擴充套件，不覆寫整份舊快照。
- 新擴充套件尚未被目前GNOME session發現時，保存啟用設定並要求使用者儲存工作後登出再登入。沒有強制重啟GNOME/Fcitx。
- 已知啟動錯誤與過期狀態會報實際錯誤，不一律假稱重新登入即可修好。
- panel模式供既有1.5.0安裝只補面板；不改輸入法註冊。check只核對；--skip-desktop-panel明確略過。
- 非GNOME及未支援GNOME版本保留原面板並提示；移除AI新酷音不移除共用Kimpanel。
- 主機真實GNOME的read-only check已通過；沒有對目前已正常運作的面板重做安裝。

## 最終測試

| 項目 | Ubuntu26.04 | Noble PRoot24.04 |
|---|---:|---:|
| 面板選版／校驗／保留／失敗／重試／政策 | 24 PASS | 24 PASS |
| 安裝器含GNOME整合 | 34 PASS | 34 PASS |

安裝器包含31個必需資源各在check/install兩模式省略時拒絕，共62個子情境。新增GNOME安裝使用合成桌面後端與實際隨附zip、檔案寫入；不是在使用者桌面重裝。既有非GNOME路徑用真正獨立Python程序及臨時HOME/XDG測試。Noble以非root PRoot執行，沒有略過root保護。

早期新增runpy測試在sys.modules還原後重載原生GI型別，造成GType重複註冊；測試改為先在合成環境載入GTK，再進入module mock，最終34案全通過。這是測試隔離修正，不是更改產品GI行為。初版原始失敗log亦保留。

只改安裝與版本資訊。最終ELF SHA256仍為2658b4acd4537566ff64b6794cc355aec0f4ff9baf7cd2c7745eeb43759a0301，與1.5.0使用者驗收及雙環境31套原生測試的模組逐位元相同；沒有把舊測試數當成此次重跑。更新版本比較另7項通過。

## 來源與授權

官方GNOME Extensions原樣zip：
- Kimpanel83：b8d83c1bc6e903a280dc0492b9b4e3be4b2713ab96c669d1ae90e625eacf675f
- Kimpanel92：7a12cddb91964e3aaf207f794ede485f581567fce5bbae0370399159ccddc31a

GPL-2.0原授權、完整對應來源（含po、建置檔、schema）一同提供。每版8個JavaScript／stylesheet／schema來源檔逐位元核對官方zip，metadata支援版本也一致。
來源commit：83為7c7cbfd5362e1dcfb48dfc19814f9e66db445d09；92為b1e7718f445666cbe4e19ead8422f316e8cb3e39。

官方頁：https://extensions.gnome.org/extension/261/kimpanel/
上游定位建議：https://github.com/fcitx/fcitx5/issues/1672

## 交付

產品來源commit：d23587640fda5359939e1278fbcd260a0410a4fe。
封裝：AI-Chewing-Ubuntu24.04-amd64-1.5.1.tar.gz，705724bytes。
SHA256：1f4b856708b6f33abff836a7b51018c737923062a36f1e506ef519c746feee15。
60項manifest全部通過。先前未發布候選已保留於linux-151-validation/candidate-29528a6，沒有覆寫其內容。
正式交付位置：/home/defu/Documents/project/releases/AI-Chewing/1.5.1/。
最終日誌：linux-151-panel/。程式碼工作樹：/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-151-panel。
