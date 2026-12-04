# Linux 設定套用時保留目前輸入狀態

更新時間：2026-12-04T16:13:48+08:00

## 修正原因與語意

GTK Apply 即使僅修改 F、APP 或快捷設定，也會提交完整 native 設定。原 populateConfig 無條件套用 DefaultEnglish 與 DefaultFullSpace，因此會把手動或 APP 選定的目前模式覆寫。另一個 host 0.11 特有問題是對相同鍵盤配置再次呼叫 chewing_set_KBType 仍會清除未完成注音讀音；Noble 0.6 不會。

現在只有 layout 確實不同才呼叫 set_KBType。引擎首次建立時套用中英與全半形預設；後續只有該預設值真的改變且沒有中文緩衝、未完成讀音、ASCII 組字或 F 手勢時，才立即套用。組字中更改的預設保留到下次引擎啟動，不在之後提交文字時突然套用。無變更或其他設定的儲存完全保留目前模式與文字。這不改變 APP 規則於下次 visit 套用的契約。

populateConfig 與 reloadConfig 仍取消首字母長按及雙 Shift 手勢，保留未提交原文；F 手勢維持已擷取的映射快照與 key-up ownership。

## 實測

- Noble 24.04 / libchewing 0.6：新配置保留 pipeline 21 案通過。
- Host Ubuntu 26.04 / libchewing 0.11：同 21 案通過。
- Noble 既有 typing 31 案、initial-letter 23 案通過。
- Host 既有 typing 32 案、initial-letter 23 案通過。
- 反證：新測試以舊版 addon 執行，在第 2 案「手動英文後無變更 Apply」失敗，並非只能驗證修正版的空測試。
- 只跑此次受影響的 pipeline，未重跑無關整套測試。

保留測試包括手動中英／全半形、F 映射重新載入、磁碟 reload、測試兩字、未完成注音、ASCII 大寫預覽、雙 Shift 取消、APP 手動 override 與下次 visit、F 預覽與放開、原生候選選字。

測試 fixture 過去利用錯誤的每次配置重設模式來清理案例；現在明確重設 fixture 的 native mode/shape，產品 runtime 不使用此測試清理。initial-letter 的 100ms timer 案揭露另一個真問題：addTimeEvent accuracy=0 在 systemd event backend 表示允許預設 250ms 延後，並非零誤差。產品 timer 現改為 1000µs，與 F timer 相同；測試 timer 也明確設定 1000µs，保持原本 130ms 的檢查（不是放寬到超過預設時間）。修正後 Noble/host 全部 23 案通過。失敗定位記錄 initial-debug.log、host-initial-debug.log 保留。語意依據：[systemd sd_event_add_time 官方文件](https://www.freedesktop.org/software/systemd/man/254/sd_event_source_get_time.html)。

以乾淨 pinned upstream 再生成 source-audit，eim.cpp/eim.h 與實際建置的 source2 位元組一致。

這些是載入實際 addon 的 Fcitx 事件測試；keyboard-us 為最小不處理按鍵 fixture。沒有啟動使用者桌面、安裝輸入法或修改個人設定／詞庫，GUI 與實體鍵盤驗收不包含在此結果內。

## 證據與位置

原始證據：Project/ckai-ubuntu24-build/work/config-preserve-verify。
獨立工作樹：Project/ckai-ubuntu24-build/work/linux-config-preserve。
正式日誌：本目錄 linux-config-preserve/。
