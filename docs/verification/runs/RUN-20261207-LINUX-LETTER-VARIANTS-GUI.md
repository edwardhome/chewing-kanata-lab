# Linux 單字母候選：設定頁、存檔與原生串接驗證

更新時間：2026-12-07T13:27:43+08:00
工作樹：`feature/linux-letter-variants`，基底 `8ad77ec`。測試版本：`1.6.0-dev.ubuntu.1`。
本報告範圍是 GUI／Python 後端與共享合成檔案驗證。APP 自動切換依使用者決定暫緩，未更動 APP 邏輯、Kimpanel 或現用環境。

## 功能

- 獨立「字母候選」頁加在全部既有頁面之後，APP 頁仍是 index 2；工程詞彙頁提供直達按鈕。
- A–Z 選擇器、候選新增／編輯／移除／上移／下移、獨立啟用開關。
- 原輸入 A／a 等固定為第 0 列，不可編輯、移除或移動。使用者表內與實際原輸入相同的項目由 runtime 去重；刪除表內 A 或 a 不影響原輸入優先權。
- 每個候選顯示 Unicode 名稱／碼點與完整 tooltip，可辨識 Latin A／Greek Α、Greek μ／micro µ。
- 逐字母及全部還原均需確認，先建立草稿。匯入 JSON 顯示完整候選預覽，取消不改草稿；確認匯入仍不寫入使用者檔案。匯出有預覽，匯出既有檔案時保留備份。
- 專頁上方「儲存字母候選」是唯一儲存入口，寫入後呼叫 Fcitx ReloadAddonConfig；全域「套用」不寫此頁。未儲存草稿納入關閉確認。
- 說明明確區分「注音模式 Shift＋字母開始英文組字」與直接英文模式。

GUI 主檔僅有頁面 wiring、dirty guard、工程頁直達與版本文字變更，沒有修改全域 Apply transaction，也沒有放寬既有工程詞彙的兩字元輸入碼下限。

## JSON 與資料保護

路徑為 `settings_store.config_dir()/letter-variants.json`。格式僅接受：

```json
{"version":1,"enabled":true,"letters":{"a":["a","Å","α"],"...":"此處僅示意，實際必須完整列出 a–z","z":[]}}
```

上方是欄位示意，不可直接匯入；可匯入範本為套件中的 `letter-variants.default.json`，包含完整 26 組。

驗證要求：version 必須是整數 1，enabled 必須是布林；a–z 恰好 26 個小寫鍵；每組 0–64 筆有序且不重複的 Unicode 字串；每筆 1–8 個 Unicode scalar、UTF-8 不超過 32 bytes；整份 JSON 不超過 65,536 bytes。拒絕重複 JSON 欄位、未知欄位、空白、Cc/Cs 控制／surrogate 與工程詞彙既有 bidi／零寬格式範圍。大小寫、組合字元及順序保留，不做正規化或靜默截斷。

使用者檔不存在時才載入內建表，而且單純開啟頁面不寫檔。無效既有檔案會顯示頁內錯誤，整個設定視窗仍可使用；不自動改成預設或覆寫。只有明確建立預設／匯入有效草稿，再按專頁儲存，才可取代已知 revision 的異常檔案，並先備份原 bytes。符號連結、非一般檔案或無法安全讀取的路徑禁止取代。

存檔重用 settings_store 的設定鎖、檔案鎖、revision、寫入前再次比對、原 bytes 備份及原子替換。遇到另一視窗修改時，保留外部檔案與目前草稿。檔案已儲存但 D-Bus reload 失敗時，明確回報「已儲存但尚未載入」，不宣稱回復或成功生效。

## 實際結果

| 測試 | Ubuntu 26.04 主機 | Ubuntu 24.04 Noble PRoot |
|---|---:|---:|
| Python 字母候選後端 | 26 PASS | 26 PASS |
| 真 GTK 字母頁／FakeController | 26 PASS | 26 PASS |
| 既有設定頁回歸 | 39 PASS | 39 PASS |
| 真 GTK＋私有 Fcitx D-Bus 儲存／重載 | 9 PASS | 9 PASS |
| 新 native pipeline，直接讀 GUI 儲存的同一份 bytes | 77 PASS | 77 PASS |

後端涵蓋完整 schema、Unicode／長度／bytes 限制、原文優先、停用、重複鍵、空表、異常檔、符號連結、備份與並行修改。GTK 測試實際開啟新增、編輯、還原、匯入／匯出及關閉確認 dialog，不以替換 dialog.run 假裝按過確認。

目視檢查兩個環境 920×620 截圖，原輸入固定列、Unicode 欄、所有操作列與專頁儲存鍵均可見。候選清單本身可捲動，不靠拉高視窗才找到儲存。

## GUI → JSON → native 的共享證據

第一階段在新的私有 HOME、D-Bus session 與 Xvfb 中，使用真正 Fcitx backend 開啟 GTK 設定；透過真新增 dialog 加入合成候選 Æx，設定 A／L 的順序，再呼叫專頁 Save／ReloadAddonConfig。確認原生設定與完整 schema 未改動，全域 Apply 不會寫入尚未儲存的字母草稿，重新開啟能讀回相同資料。

Host 與 Noble 最終產生的檔案 SHA256 相同：

```text
b21bc4237c13ae90ec9552be47a5aa352668fa689c9f202786538be02707bece
```

檔案為 `work/linux-letter-gui-verify/dbus-host/gui-saved-letter-variants.json`，另有 `dbus-noble/` 同 bytes 副本。預期 runtime 候選：
- A：原文 A、Å、α、a、Æx。
- L：原文 L、Λ、λ、l。

第二階段由 native 工作項將上述檔案原 bytes 載入另外的隔離 HOME，使用新 module 執行真 Fcitx InputContext 事件管線。77 項中的 71／72 明確驗證 A／L 同表順序；Tab 能依序選取，Enter 提交 Æx，沒有混入內建預設。管線驗證後隔離檔案仍與來源 bytes 相等。這是分成兩階段的自動化證據，不是使用者 GNOME 桌面或實體鍵盤驗收。

## 重跑命令

以下路徑全在 Project；每次輸出目錄必須尚未存在。

```bash
repo=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-letter-variants
out=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-letter-gui-verify
build=/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-160-validation/build
bash "$out/run.sh" "$repo" "$out/host-repeat"
bash "$repo/packaging/linux/ubuntu24/test_letter_variants_dbus.sh" \
 "$repo" "$build/src/libai-chewing.so" "$out/dbus-host-repeat"
```

`run.sh` 明確隔離 HOME、XDG、TMP、runtime，設定 `PYTHONDONTWRITEBYTECODE=1`，依序執行：

```bash
python3 -B "$repo/packaging/linux/ubuntu24/test_letter_variants.py"
dbus-run-session -- xvfb-run -a -s "-screen 0 1366x768x24" \
 python3 -B "$repo/packaging/linux/ubuntu24/test_letter_variants_ui.py"
dbus-run-session -- xvfb-run -a -s "-screen 0 1366x768x24" \
 python3 -B "$repo/packaging/linux/ubuntu24/test_settings_ui.py"
```

Noble 的 unit／GTK runner：

```bash
/home/defu/Documents/project/ckai-ubuntu24-build/enter-test-user.sh \
 bash /work/linux-letter-gui-verify/run.sh /work/linux-letter-variants \
 /work/linux-letter-gui-verify/noble-repeat
```

Noble 真 D-Bus 需要 UID 1000 的 passwd entry；目前 rootfs 無此 entry，因此只在測試執行環境綁入主機 passwd/group 供查詢，沒有寫入主機檔案或 rootfs：

```bash
base=/home/defu/Documents/project/ckai-ubuntu24-build
PROOT_NO_SECCOMP=1 LD_LIBRARY_PATH="$base/bootstrap/tools/usr/lib/x86_64-linux-gnu" \
 "$base/bootstrap/tools/usr/bin/proot" -i 1000:1000 -r "$base/rootfs" \
 -b /dev -b /proc -b /etc/passwd -b /etc/group -b "$base/work:/work" -w /work \
 /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 \
 bash /work/linux-letter-variants/packaging/linux/ubuntu24/test_letter_variants_dbus.sh \
 /work/linux-letter-variants /work/linux-160-validation/build/src/libai-chewing.so \
 /work/linux-letter-gui-verify/dbus-noble-repeat
```

原生 pipeline 可將上述 GUI JSON 作為第 4 個參數傳給 `adapters/fcitx5/ubuntu/test_letter_variants_pipeline.sh SOURCE BUILD NEW_TEST_HOME GUI_JSON`；不要對已有 test HOME 執行。

## 證據與限制

精簡證據在 [letter-variants-gui](letter-variants-gui/)：
- `host-backend.log`、`noble-backend.log`：26。
- `host-gtk.log`、`noble-gtk.log`：26。
- `host-settings-regression.log`、`noble-settings-regression.log`：39。
- `host-dbus.log`、`noble-dbus.log`：9。
- `pipeline-host-gui.log`、`pipeline-noble-gui.log`：77。
- `letters-host.png`、`letters-noble.png`：目視檢查過的專頁畫面。
- `gui-saved-letter-variants.json`、`gui-saved-letter-variants.expected.json`：純合成共享 fixture。

完整執行資料保留於 `work/linux-letter-gui-verify/{host2,noble2,dbus-host,dbus-noble}`；第一輪畫面調整前資料也保留。Noble 有既存 Adwaita SVG pixbuf loader 警告；Host Python 3.14 的 GTK 測試有 asyncio deprecation warning，均未阻擋功能檢查。

未安裝、重啟或切換現用輸入法；未讀私人詞庫，未修改 APP 規則／GNOME 擴充／Kanata，未改 Mac／Windows、commit、push、tag 或 Release。實際桌面 Shift＋字母、Tab／Enter 與自訂候選仍待使用者安裝後驗收；APP 切換仍暫緩，不能把本輪字母候選測試視為 APP 問題修復。
