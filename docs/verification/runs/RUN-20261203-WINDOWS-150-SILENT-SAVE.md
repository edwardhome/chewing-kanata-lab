# Windows 1.5.0 同版本提示修正驗收

更新時間：2026-12-03T17:43:40+08:00

## 授權與範圍

使用者明確要求關閉「詞彙已儲存；同時變動的學習紀錄已另存，等待合併」提示，保留功能，直接以 1.5.0 發布。本次依此授權替換同版號套件與版本標籤；不安裝、不重新註冊或重啟輸入法，不修改個人詞庫，Mac 與 Ubuntu 不變。

`PersistentEditor::take_persistence_warning()` 對已校驗的並行學習快照回傳 `None`。快照寫入、讀回校驗與儲存失敗分支保持原樣。Ctrl＋數字明確加詞的小提示並未移除。

## 來源

- 套件外層來源：`b0922ec30e12c6816010b96f507c92945143470d`。
- Native：`3bb6549eaf7469da82de367532c4311e4b76fe89`；tree：`c5c3a7b0daf4d70f4fc2ec819db419a658add7ff`。
- Preferences：`72a0158f82d7b00510a6d43040c1c19397bf2b60`，來源未變，因共用核心更新而重建。
- 發布標籤將包含本驗收文件；套件 manifest 保留實際編譯來源，不以後續文件提交冒充編譯來源。

## Windows 自動驗證

| 項目 | 結果 |
| --- | --- |
| Native 詞庫測試 | 21 通過、0 失敗、1 忽略、13 篩除 |
| 明確執行公開字典完整編輯器測試 | 1 通過、0 失敗、0 忽略、34 篩除 |
| 相異測試總數 | 22 通過 |
| Native locked/offline Release 建置 | PASS |
| Preferences locked/offline Release 建置 | PASS；沿用未變更之前端產物 |
| 完整 Native patch 重播 | 72 個 patch；重播 tree 與編譯來源相同 |
| Preferences patch | 43 個；來源未變，本輪未重跑完整重播 |
| 封裝 | ZIP CRC、36 個 manifest 檔案雜湊、3 個 AMD64 PE 通過 |
| 靜態內容比對 | 32 個非版本／非 PE 檔案與上一包完全相同 |
| PE 版本與安裝預檢 | FileVersion／ProductVersion 1.5.0；ValidateOnly 通過 |
| 安裝、重新註冊、真實鍵盤與 GUI | NOT_RUN；使用者自行安裝 |

測試命令：

```text
cargo test --locked --offline --release -p chewing_tip_core --lib native_lexicon::tests
cargo test --locked --offline --release -p chewing_tip_core --lib native_lexicon::tests::public_dictionary_full_editor_roundtrip_and_readonly_startup -- --ignored
```

第二個測試使用公開字典與隔離合成使用者資料。並行測試確認兩個編輯器新增的詞仍可取得、第一份學習紀錄不被覆蓋、第二份快照 bytes 完整，重試後仍無此提示。完整編輯器測試包含重新開啟後讀回，以及唯讀／鎖定時真正的儲存失敗提示仍存在。

先前英文補全的 238 項測試與候選回歸記錄沿用既有 1.5.0 驗收；本輪未改動該核心，未宣稱重新執行。

## 套件與交付

- 檔名：`AI-Chewing-Windows-x64-1.5.0.zip`。
- 新 SHA-256：`91872d496bd499e0dce5cc1dd99134784a72e7eee684c6d6d9c6a98fdf889dbc`，11,677,491 bytes。
- 舊 SHA-256：`b4252be516a3fdc55cc3ce706d6c514390558f673e3dcb887c4ebdf156c1cb33`。
- Mac 與 Synology 本機交付副本讀回一致，舊包保留在 `1.5.0/archive/before-silent-save/`。未驗證 Zbook 同步。
- WorkstationX 本機交付完成，舊 ZIP 與 payload 保留在隔離開發目錄 `.cache/silent-save-150/previous-release/`。
- X: 同名 ZIP 已替換並讀回校驗，臨時複製排程已移除。
- 首次 Windows ZIP 原子替換因 PowerShell 的 null 備份參數繫結失敗，舊 ZIP 未受損；改用明確備份路徑後完成。第一次 X: 複製因來源仍是舊 ZIP 而安全中止，完成本機替換後重試通過。
- 現有安裝器以版本加原生來源 hash 區分目錄，因此同版號可放入新來源目錄；本輪只檢查程式與 ValidateOnly，未實際安裝。

版本不變，舊 1.5.0 不會顯示更高版號更新。請重新下載 ZIP、自行執行安裝，再重新開啟使用輸入法的應用程式。

原始驗證證據見 [windows-1.5.0-silent-save](windows-1.5.0-silent-save/)。此文件記錄發布前驗收，實際遠端發布結果須以 GitHub Release／refs 與交付雜湊查驗為準。
