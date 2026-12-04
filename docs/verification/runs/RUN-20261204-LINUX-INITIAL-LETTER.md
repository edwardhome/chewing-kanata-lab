# Linux 首字母長按轉小寫

更新時間：2026-12-04T15:49:12+08:00

## 行為

對齊 Windows `initial_letter_hold_delay_ms`，新增 `InitialLetterHoldDelayMs`，預設 250 毫秒，允許 100–1000。只作用於中文模式中以 Shift＋字母開始的未提交英文組字。

- 短按 Shift＋S／Shift＋F 保留大寫。
- 字母持續按住到門檻即轉小寫；可先放開 Shift。依 Windows 現有 `initial_hold_works_for_f_key` 合約，長按 Shift＋F 是小寫 f，不進 F 符號層。
- 原始字串保持候選第一順位，轉換時重新建構英文候選；沒有自動採納完成詞。
- 同鍵 autorepeat 不追加重複字元；可由真實 timer 或 elapsed keyup／repeat fallback 結算一次。
- 另一鍵、編輯、快捷鍵、focus、reset、能力變更、設定重載與模式變更會取消，generation 與 Trackable InputContext 防止舊 callback 更改新輸入情境。
- 與 F 分層使用獨立 timer、設定、generation；不回寫已提交字串。

## 驗證

受測模組 SHA256：`260712f357eaec7bc5d743be03749ffb6d9c3803b7f8419c436e3439145b3765`。

- Ubuntu 24.04 Noble：首字母 **23 項 PASS**。
- Ubuntu 26.04 host：同一 Noble Release 模組、host runtime libraries，首字母 **23 項 PASS**。
- 同次 Noble 乾淨生成與 Release 建置後，既有 21 組契約、80 項整合、19 項 layout、31 項打字設定亦通過。
- 實體鍵盤／GUI：**NOT_RUN**，不以 headless 當桌面驗收。

案例包括：設定邊界、大寫 S／F 短按、事件 fallback、repeat、Shift 提前放開、時間戳 wrap、另一字母／退格／Ctrl 取消、直接英文不改寫、無後續事件的真 timer、小寫 f 不進符號層、雙 timer 獨立、keyup／reset／focus／敏感輸入／reload／generation 取消、普通 F＋2 符號輸出。

原始日誌：`linux-initial-letter/`。只使用 Project 下全新測試 HOME，不接觸私人詞庫或 live IME。`test_headless.sh` 已納入 `test_initial_letter_pipeline.sh`。

## 整合

`prepare_source.py` 末尾依序執行 `apply_typing_settings(replace, p)`、`apply_initial_letter_hold(replace, p)`。後者使用既有 `ASCIIComposition(initial, lexicon_)` API；工程詞庫與一般英文詞庫的載入不由此 patch 管理。整合端 APP manualOverride／自訂快捷鍵若修改 observeDoubleShift，須保留首行 `handleInitialLetterEvent(event)` 以及模式改變時的 `cancelInitialLetterHold()`。
