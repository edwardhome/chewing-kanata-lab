# Linux 單字母候選原生驗證

驗證時間：2026-12-07T13:30:14+08:00

工作區：/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-letter-variants
分支：feature/linux-letter-variants，基底 8ad77ecd94530ce07f86b0c2a221cba1a7586e8f，本專項沒有 commit。

## 結果

| 項目 | Ubuntu 24.04 Noble PRoot | Ubuntu 26.04 host |
|---|---:|---:|
| 原生單元測試 | 99 / 99 PASS | 99 / 99 PASS |
| 真實 Fcitx5 module + Instance 標準 pipeline | 75 / 75 PASS | 由下列 77 案例包含 |
| 同一份 GUI Save bytes 的 pipeline | 77 / 77 PASS | 77 / 77 PASS |

整體 runner 較早編譯的是 74 案例版本。之後只增加 Space 原有語意驗證，標準入口為 75 案例；提供 GUI Save fixture 時另加 A/L 兩案，成為 77 案例。差異只在測試，產品碼與已建置模組不變。74、75、77 並非三套互不重複的覆蓋。

新模組 SHA256：ede3cddbc9ed900668172763c794425ca709c87c8d6bada0bf36a1225d11e42f。

## 實作與覆蓋

- 單字母走獨立候選路徑，原文保留大小寫並固定在第 0 項，A/a 共用表列，去除與原文相同項。全部 64 候選可選；提示每頁 5 項，索引/總數與頁面跟隨選取。
- JSON 檢查完整 26 鍵、每列最多 64 筆、字串長度/UTF-8/禁止字元、版本及重複欄位。嚴格重複鍵模式預設關閉；既有呼叫仍採原有覆蓋行為，新 loader 才啟用拒絕。
- 使用者完整表存在時優先。僅不存在時用模組旁預設表；無效、符號連結、目錄或不可讀檔案使本功能不提供候選，保留原檔。停用、無效或空列時，單字母只剩原文。
- 二字元以上沿用原有英文/工程詞庫。編輯使用原文；Tab/上下方向鍵明確選取，Enter 或 Space 沿用原本提交語意。普通輸入不會自動變成希臘字母。
- 單元 99 案例含 A–Z/a–z 52 案例、順序與原文、64 筆極限、Unicode、錯誤 schema、strict opt-in、停用與空列、使用者檔案優先/保留。
- 真實模組 pipeline 75 案例含預設 A/L、52 種大小寫、編輯/Backspace/Escape/reset/focus、全部 64 候選逐項與分頁、錯誤設定不回退、不改檔、二字元以上 Sio2 → SiO₂。
- pipeline 另驗證正常 Space 提交原文、明確選 α 後 Space 提交、Shift+F 大寫、真正初字長按 timer、小寫 raw-first 重建，以及希臘候選預覽後 F hold 使用原始 A@/a@、unused F 回復及 reset 防重放。
- 沒有修改 APP 切換、既有 F 手勢實作或 live desktop。

## GUI Save 到原生模組

原始 fixture 由 GUI 專項產出：

/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-letter-gui-verify/dbus-host/gui-saved-letter-variants.json

此專項直接讀取原始 bytes，放入全新隔離 HOME，未修改原 fixture。真實模組顯示 A 原文先，再依次 Å、α、a、Æx，Enter 提交 Æx；L 原文先，再依次 Λ、λ、l，Enter 提交 l。沒有混入預設其他候選。

讀取當下逐 byte 相等 assertion 通過；保留原生載入快照，以免後續案例重載設定後失去比對依據。GUI 原始檔與兩環境載入快照 SHA256 完全相同：

b21bc4237c13ae90ec9552be47a5aa352668fa689c9f202786538be02707bece

本報告驗證 Save 產物進入原生模組；GTK/D-Bus 操作由 GUI 專項報告記錄。

## 負控制與測試歷程

同一新 pipeline 對既有 1.5.2 模組，第 1 案例原文 A 通過，第 2 案例 Tab A → a 失敗，exit 134，證明能辨識舊版沒有新功能。舊模組 SHA256：

db31d79ec0492ddc38dce2b1373c636b5d57b59f571def2fbb9f2ca44c306434

最初單元 schema fixture 用 dumper 輸出浮點 1.0，dumper 正規化為整數 1，造成錯誤拒絕斷言。已改為 1.5，另以原始 JSON bytes 測試 1.0 型別拒絕。修正只在測試，初次 log 保留於 work/linux-letter-engine-verify/unit-noble-1.log。

## 證據與入口

證據目錄：[linux-letter-variants-native/](linux-letter-variants-native/)，SHA 與次數見 [evidence.json](linux-letter-variants-native/evidence.json)。

- test_fcitx5_letter_variants.cpp 連結 fcitx5_engineering_lexicon.cpp、fcitx5_json.cpp，使用 -UNDEBUG；argv1 為尚不存在測試目錄。
- ubuntu/test_letter_variants_pipeline.sh GENERATED_SOURCE BUILD NEW_TEST_HOME [GUI_SAVED_JSON]；一般 75 案例，可選 fixture 為上述已儲存內容，77 案例。
- 專項 harness、獨立 HOME 與原始 logs 均在 work/linux-letter-engine-verify/。未寫整體 runner 的 build/tests 目錄。

## 限制

未安裝或重新啟動使用者輸入法，未讀寫私人詞庫。這些是合成按鍵進入實際模組的自動驗證，不代表實體鍵盤、真實應用程式或 Wayland/X11 游標/選字框驗收。仍由使用者安裝後測試。
