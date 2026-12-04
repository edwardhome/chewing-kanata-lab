# Linux 1.5.0 設定介面與資料保護驗證

更新時間：2026-12-04T16:39:19+08:00

## 交付

新增獨立 GTK 設定程式，由應用程式選單的「AI新酷音設定」開啟。包括原生打字設定、圖形 F 分層、APP 規則、快捷鍵、工程詞彙、管理詞庫、Fcitx 外觀入口、繁簡預設、安全恢復要求及更新檢查。

原生欄位讀取 Fcitx schema，不複製一套可能失效的設定列表。libchewing 能力探測使用合成臨時詞庫；Noble 不支援的選項停用。主機設定、私人詞庫、Kanata 與輸入法程序未修改。

## 雙環境驗證

| 套件 | Ubuntu 26.04 | Noble PRoot 24.04 |
|---|---:|---:|
| 設定儲存：原子寫入、並行寫入衝突、精確備份、失敗保留與回復衝突 | 12 PASS | 12 PASS |
| APP 規則後端 | 10 PASS | 10 PASS |
| 自訂快捷鍵後端 | 7 PASS | 7 PASS |
| Windows 工程 JSON/TSV 交換與無損保護 | 16 PASS | 16 PASS |
| 正式更新比較與官方平台下載連結 | 7 PASS | 7 PASS |
| GTK 介面與行為（合成控制器） | 31 PASS | 31 PASS |

以上非 GUI 後端共 52 項／環境；GTK 另 31 項／環境。原生管理詞庫 backend、實際 Fcitx D-Bus 往返、繁簡與恢復另見整合／安全恢復報告，避免重複加總。

## GTK 範圍

驗證 F 48鍵／還原、APP 保存、主設定交易失敗回復、原生正規化讀回、多視窗衝突、工程完整預覽／批次編輯／三格式交換／中文別名、管理詞庫篩選／分頁／關聯／逐項匯入／全量覆蓋預覽、繁簡獨立套用、恢復要求顯示與更新下載。管理資料以同一快照取得內容和revision；舊表單修改／刪除會拒絕覆蓋新資料。

使用新的 HOME/XDG、私人 D-Bus 與 Xvfb，GDK_BACKEND=x11、scale1；控制器與資料為合成fixture。早期畫面受繼承的桌面D-Bus縮放設定影響，已改為私人 dbus-run-session，最終證據採 isolated.log。截圖改用實際 Gdk window 大小，避免 CSD 裁切；920×620畫面有明確捲軸與底部套用按鈕。三個分頁截圖留於 Project 的 engineering-gui-verify，未包含私人資料。Noble最小環境的初版截圖缺CJK字型而顯示方框；安裝說明補上fonts-noto-cjk，獨立視覺補驗另行記錄，不把初版方框稱作中文可讀驗收。

這些測試不代表使用者實際輸入框、Wayland/X11游標座標、實體鍵盤或真實應用程式已驗收。

## 重用入口與證據

- packaging/linux/ubuntu24/test_settings_backends.sh NEW_OUTPUT
- packaging/linux/ubuntu24/test_settings_ui.py：需 CKAI_SETTINGS_TEST_ISOLATED=1、Project內TMPDIR、私人D-Bus與Xvfb。
- 原始最終日誌：linux-150-settings/{host,noble}/。
- 主設定原生D-Bus、能力探測與繁簡設定測試：安全恢復報告。

## Noble 中文字型補驗

僅在既有 Noble PRoot 安裝 fonts-noto-cjk，未改 WorkstationY 主機。重新執行隔離 GTK 31項全部PASS，三個分頁重新渲染，確認繁體中文標籤、註解與中文別名可讀。Codex複審工程詞彙頁920×620截圖，捲軸與底部套用完整；早期方框截圖不作視覺通過證據。相關安裝／字型探測與確認紀錄在 linux-150-settings/noble/。
