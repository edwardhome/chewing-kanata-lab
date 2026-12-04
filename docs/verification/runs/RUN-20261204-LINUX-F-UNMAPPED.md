# Linux F 空映射原鍵行為

更新時間：2026-12-04T15:58:45+08:00

## 契約來源與修正

Windows 1.5.0 的 `chewing_tip_core/src/f_layer.rs` 明確規定空字串表示使用原按鍵，`resolve()` 回 None。TSF `tip/src/text_service/chewing.rs` 在 Held 層收到未映射鍵時呼叫 `resolve_f_gesture`：未使用符號層時還原 F 一次，使用過則完成既有符號、不補回 F，然後沿正常按鍵流程處理原鍵。之後的 F keyup 只負責結束所有權。

Linux 原本 Held 層在無映射時直接 filterAndAccept，將按鍵吞掉，與圖形設定頁的「留空使用原鍵」不符。本次增加同樣的還原／完成流程，保留 `ObservedRelease` 的 F keyup 所有權；原鍵不再被吞掉。

Backspace 只有在層內還有符號時才編輯符號；空符號層時回到原本退格行為。使用歷史以 gesture `layerUsed()` 判斷，避免 Enter 已提交或退格刪空後誤補 F。借用孤立 ㄑ 時不重複還原。

## 驗證

基準：`9138482`；受測 Release 模組 SHA256：`8998c0e3b6adac2f118ddae86145ed5b0c6bec8119d9a3e482faca2f6807afd3`。

- Ubuntu 24.04 Noble：**15 項 PASS**。
- Ubuntu 26.04 host：**15 項 PASS**，使用同一 Noble 模組與 host runtime libraries。
- GUI／實體鍵盤：**NOT_RUN**。

案例涵蓋門檻前／後空映射、英文 f+j、標準注音 ㄑㄨ、借用孤立 ㄑ、已用／刪空／Enter 清空歷史、預設未映射 T、空 Space、空 Escape、空層 Backspace、F repeat／keyup、活動映射快照不變、新手勢採用新值與功能鍵轉送。所有長按案例都經真實 Fcitx event loop 與 addon pipeline，不是只測映射表。

只執行本變更直接相關案例，沒有重跑其他已通過套件。沒有修改 parent 工作樹、live 設定、輸入法程序或私人詞庫。原始證據在 `linux-f-unmapped/`。

## 整合

`patch_f_unmapped.py` 對產生的 `src/eim.cpp` 做末段修正；`prepare_source.py` 呼叫 `apply_f_unmapped(replace)`。測試已加至 `test_headless.sh`，最終整合包可沿既有檢查執行。
