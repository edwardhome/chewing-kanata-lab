# Ubuntu APP 預設模式驗證

更新時間：2026-12-04T15:34:29+08:00

來源分支：`feature/linux-app-defaults`，基準 `6c290ed`。測試建置位於 `/home/defu/Documents/project/ckai-ubuntu24-build/work/app-defaults-verify`，未安裝或重啟使用者輸入法。

## 行為

- 預設啟用 APP 規則；沒有私人檔案時載入包內 `resources/app-rules.default.json`，涵蓋 Ptyxis、GNOME Terminal、GNOME Console 及 Nautilus 的 binary／desktop 精確 ID。
- WorkstationY 現有 `/usr/share/applications/org.gnome.Ptyxis.desktop` 與 `org.gnome.Nautilus.desktop` 已唯讀確認；真實 Fcitx frontend 回報值仍待 GUI 驗收，不能把 desktop 檔存在當成端到端驗證。
- 私人檔案完全優先；空規則停用預設；壞檔不覆寫、也不回退預設。C++ 讀取限制 1 MiB。
- 僅在 activation 的安全空組字狀態套用模式，英文仍為同個新酷音引擎。雙 Shift 手動模式覆蓋同次 APP 使用，切換其他 APP 才開始新次使用；未設定規則的 APP 不因手動切換而新增強制模式。
- 每次 focus-in 讀回規則，規則更新下次 APP 使用生效，不依賴輸入法重啟。focus-in 觀察涵蓋正在使用其他輸入法的 APP，避免舊次使用一直存活。
- `app_rules.py` 提供 GUI 可 import 的載入／儲存／新增／刪除與程式清單 API；原子替換與唯一備份，拒絕符號連結和既有壞檔。只列 desktop 元資料及同 UID `/proc/*/comm`，不讀視窗標題、命令列或私人文字。

## 已執行

| 項目 | Noble 24.04 PRoot | Ubuntu 26.04 主機 |
| --- | --- | --- |
| 實際 addon + Fcitx Instance APP pipeline | PASS，14 項 | PASS，14 項 |
| 既有雙 Shift pipeline 回歸 | PASS，32 項 | PASS，32 項 |
| APP 規則 C++ 契約 | PASS，3 組 | PASS，3 組 |
| Python 維護 backend | PASS，10 項 | PASS，10 項 |
| Release 編譯 | PASS | 使用 Noble 受測二進位載入主機函式庫 |
| 實體鍵盤、GUI／Wayland／X11 | NOT_RUN | NOT_RUN |

APP pipeline 含：終端機／檔案總管預設、手動 override、same-app refocus、跨 APP 返回、其他 APP 使用 keyboard 模式、私人規則優先／下次 visit 更新、空檔／壞檔、安全欄、未完成注音、功能關閉、英文短 F、英文 F 長按符號。

測試以真實 Fcitx `InputContext::keyEvent -> Instance::postEvent` 載入模組；`keyboard-us` 使用最小 passthrough fixture，不能當成原生桌面前端驗證。組字保留 case 直接呼叫 engine activation，以避免測試自身的 focus-out 原生提交先清空組字。

受測模組 SHA256：`c34076cc6cd1415c9b4e02420f902ab39a613996f6a8727052b9183b3dab17f2`。
已由乾淨 pinned upstream 重新執行 `prepare_source.py`，`eim.cpp` 與 `fcitx5_app_rules.cpp` 均與受測生成檔一致。

## 可重跑入口

- `adapters/fcitx5/ubuntu/test_app_rules_pipeline.sh GENERATED_SOURCE BUILD NEW_TEST_HOME`：需要 Fcitx／chewing 開發套件；在 Noble 編譯後，主機可直接執行同一個 `BUILD/test-app-rules NEW_TEST_HOME BUILD/src/libai-chewing`。
- 測試前將包內預設 JSON 放入 `BUILD/src/resources/app-rules.default.json`。
- `TMPDIR=PROJECT_TMP python3 packaging/linux/ubuntu24/test_app_rules.py`。
- 詳細實際輸出：`ubuntu-app-defaults/`。

## 包裝介面

父任務須將 `packaging/linux/ubuntu24/resources/` 的 `app_rules.py`、`app-rules.default.json`、`APP_RULES.txt` 複製到模組相鄰 `resources/`，並納入 manifest。此分支未改 installer／package 腳本、正式版本、Tag 或 Release。
