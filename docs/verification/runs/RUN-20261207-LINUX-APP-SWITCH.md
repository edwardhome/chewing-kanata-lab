# Linux APP 設定修正與獨立設定入口驗證

更新時間：2026-12-07T10:37:00+08:00
工作樹：`fix/linux-151-install-app-f`，基底 `7cbb396`。整合版本 `1.5.2-dev.ubuntu.1`。
範圍：應用程式設定、APP 識別名稱、Fcitx 原生設定入口。未安裝、重啟或寫入使用者現用輸入法。

## 已確認的問題與修正

1. Fcitx 原生 AI 新酷音設定只顯示原生 schema，沒有獨立 GTK 設定的「應用程式」頁；若從此入口進入，就找不到 APP 管理。使用者尚未確認當時開啟的是哪一個設定入口。保留完整原生 schema，新增第一列「開啟完整設定（APP／F 分層／詞庫）」External 按鈕，直接開啟目前載入模組旁的設定程式。資源遺失時不改開其他版本。
2. 舊 APP GUI 把同一程式的桌面識別碼與執行檔當成不同規則。真 GTK 重現：只把 `ptyxis` 改為注音，`org.gnome.ptyxis` 仍是英文。新版分組顯示、一起編輯及移除；舊資料有不同模式時明示「模式不一致（請編輯）」，不自動覆寫。
3. 使用者正在使用的 Ghostty 未列入舊預設。新增 Ghostty 的桌面／執行檔識別碼；既有使用者規則檔完整優先，不靜默加入新預設。
4. APP 頁加入「新增終端機規則」「新增檔案總管規則」。新增視窗改為有捲軸的可搜尋清單，支援中文類別字詞、程式名與識別碼；保留自行輸入識別碼。只列可啟動的 desktop 應用程式，不以背景服務充數。實際 WorkstationY desktop metadata 可辨識 Ghostty、Ptyxis、Files。
5. APP 總開關在同頁可見，與原生 EnableAppInputRules 雙向連動；Caps Lock 優先時同步停用。確認新增仍需按主視窗「套用」；取消及尚未套用不寫檔。
6. 不變更 APP runtime policy。既有手動切換維持同一次 APP 造訪，離開再返回才重新套用預設。補強 runtime pipeline 對 Ghostty 與別名編輯／移除的驗證。

不以顯示名稱猜測相同應用程式；只使用明確已知別名及 desktop ID、可識別執行檔、StartupWMClass。Flatpak、Python、shell 等通用 wrapper 不會被當成 APP 別名。

## 實際結果

| 測試 | Ubuntu 26.04 主機 | Ubuntu 24.04 Noble PRoot |
|---|---:|---:|
| APP 規則後端 | 18 PASS | 18 PASS |
| GTK 設定測試（FakeController，真 GTK dialog） | 39 PASS | 39 PASS |
| APP runtime pipeline（既有 accepted module） | 20 PASS | 20 PASS |
| 新 v2 module 私有 D-Bus＋GTK GetConfig／Apply／Reload | 17 PASS | 17 PASS |
| 編譯 External command resolver | 2 PASS | 2 PASS |
| 真 Fcitx Qt External 按鈕及 argv oracle | 2 PASS | NOT_RUN |

父流程已將更新後 APP pipeline 納入 fresh `source-final-v2/build-final-v2` 全套回歸；整體結果見 [Linux 1.5.2 修正驗證](RUN-20261207-LINUX-152-FIXES.md)。

私有 D-Bus 的 17 項包含原生 schema 保留、External 不被寫成一般設定、終端機／檔案總管中文搜尋、視窗尺寸、確認但未套用不寫檔、別名整組存檔、真 SetConfig、Caps 優先、重新開啟保留規則，以及 Apply/ReloadAddonConfig 後完整 schema 與 External URI 不變。

Qt oracle 使用 Ubuntu 26.04 `fcitx5-config-qt 5.1.13-1`／Qt 6.10.2。把模組及資源複製到含空白與雙引號的隔離路徑，經真正 Qt 設定按鈕啟動 Python。僅在該副本的入口增加記錄 argv 的 wrapper，確認 executable 為 `/usr/bin/python3`、`-B` 生效、唯一 script argv 與該路徑逐字相同，再開啟未改動的 GTK 完整設定。不是只比對自製 quoting 字串。之後 Xvfb 關閉，沒有留下連接實際桌面的視窗。

目視確認 APP 主頁、兩種新增視窗、原生設定入口及已開啟的完整設定；1366×768 隔離畫面中，新增、取消、確認與套用按鈕可見。Noble 的 GTK 仍出現缺 Adwaita SVG pixbuf loader 警告，但功能檢查全部通過。這不等同使用者實際 GNOME／Wayland 或實體鍵盤驗收。

## 可重跑命令

以下主機路徑均在 Project；每次輸出目錄必須是新目錄。測試不使用現用 HOME 或 session bus。

```bash
repo=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-151-fixes
build=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-152-validation/build-final-v2
out=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-app-switch-verify
PYTHONDONTWRITEBYTECODE=1 python3 "$repo/adapters/fcitx5/ubuntu/test_app_settings_entry.py" "$out/entry-repeat"
bash "$repo/packaging/linux/ubuntu24/test_app_settings_dbus.sh" "$repo" "$build/src/libai-chewing.so" "$out/dbus-repeat"
PYTHONDONTWRITEBYTECODE=1 python3 "$repo/packaging/linux/ubuntu24/test_app_settings_external_ui.py" "$build/src/libai-chewing.so" "$out/qt-repeat"
```

Qt UI oracle 固定為 C.UTF-8、1366×768，點擊座標對應上列 fcitx5-config-qt 版本的版面。版面變動時需更新此測試 fixture，不應把座標失敗直接判成產品錯誤。測試需要已存在的 Xvfb、xwininfo、libXtst、GTK；沒有為測試安裝套件。

Noble 真 D-Bus 需要可查得 UID 1000 的 passwd entry。既有 `enter-test-user.sh` 的 rootfs 沒有該 entry，第一次測試因此不能取得 bus name；不是 APP 功能回歸。成功命令如下，僅將主機 passwd/group 綁入供身份查詢，未寫入它們或 rootfs：

```bash
base=/home/defu/Documents/project/ckai-ubuntu24-build
PROOT_NO_SECCOMP=1 LD_LIBRARY_PATH="$base/bootstrap/tools/usr/lib/x86_64-linux-gnu" \
 "$base/bootstrap/tools/usr/bin/proot" -i 1000:1000 -r "$base/rootfs" \
 -b /dev -b /proc -b /etc/passwd -b /etc/group -b "$base/work:/work" -w /work \
 /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 \
 bash /work/linux-151-fixes/packaging/linux/ubuntu24/test_app_settings_dbus.sh \
 /work/linux-151-fixes /work/linux-152-validation/build-final-v2/src/libai-chewing.so \
 /work/linux-app-switch-verify/dbus-noble-repeat
```

APP backend/GTK 的隔離 runner 保留在 `work/linux-app-switch-verify/run_python_tests.sh`，接受 repo 與新的輸出目錄；可分別由主機與 `enter-test-user.sh` 執行。原始成功目錄為 `host3`、`noble3`。APP pipeline 使用既有 `adapters/fcitx5/ubuntu/test_app_rules_pipeline.sh SOURCE BUILD NEW_TEST_HOME`。

## 官方 API 依據與整合注意

- [fcitx5 5.1.7 option.cpp](https://github.com/fcitx/fcitx5/blob/5.1.7/src/lib/fcitx-config/option.cpp)：ExternalOption 的 schema 行為、skipSave、無 URI setter、copyFrom 不更新 URI。
- [fcitx5-configtool 5.1.2 optionwidget.cpp](https://github.com/fcitx/fcitx5-configtool/blob/5.1.2/src/lib/configwidgetslib/optionwidget.cpp)：Noble 世代 Qt 5.15 的非 fcitx URI 使用 QProcess::splitCommand 啟動程式。
- [fcitx5-configtool 5.1.13 addonmodel.cpp](https://github.com/fcitx/fcitx5-configtool/blob/5.1.13/src/lib/configlib/addonmodel.cpp)：現行 launchExternalConfig 使用同契約，不經 shell。

`patch_app_settings_entry.py` 的小型 inline subclass 只覆寫 schema External 值；ChewingEngine 建構時填入依 dladdr 求得的同模組資源路徑。最初把 resolver 直接放在 header option initializer，會讓獨立 pipeline harness 多出無法連結的外部函式；已修正成建構時設定，fresh v2 build 與 pipeline 已通過。不要回用最初版本。

## 證據與限制

精簡證據在 [linux-app-switch-fix](linux-app-switch-fix/)。完整產物與早期失敗保留在 `work/linux-app-switch-verify`，未刪除：
- `reproduced-alias.log`：舊別名錯位的真 GTK 重現。
- `host3`、`noble3`：18＋39。
- `native-host.log`、`native-noble.log`：20。
- `dbus-host-final`、`dbus-noble-identity`：v2 的 17。
- `entry-host.log`、`entry-noble.log`：resolver 2。
- `qt-oracle-final-v2`：真 Qt parser／入口 2、argv JSON、兩張圖與視窗 metadata。

早期 helper 失敗（截圖環境變數、未 stage runtime_capabilities、PRoot UID、Gdk 4/3 import、configtool 不支援 positional URI）不列入 PASS。最終可重跑 helper 使用明確 GTK/Gdk 3 及正確原生頁操作。

使用者的私人詞庫、APP 規則、Kanata、現用安裝均未寫入。尚待安裝此測試包後，由使用者確認桌面入口、實際終端機／Files 進出及手動切換體感。
