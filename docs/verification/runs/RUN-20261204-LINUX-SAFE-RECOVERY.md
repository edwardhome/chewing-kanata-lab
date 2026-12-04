# Linux 安全恢復與預設簡體

更新時間：2026-12-04T16:38:06+08:00

## 行為

設定頁送出 input-recovery.json 單次 request_id 與時間戳；引擎只接受 30 秒內非未來的有效要求。無焦點、密碼／敏感欄位、中文緩衝、未完成讀音、ASCII 組字、候選、F 手勢／持有 key-up、修飾鍵按住、Caps 鎖定英文時都不消耗有效要求，也不刪除或提交文字。下一次安全按鍵才恢復中文。過期／未來 token 會記為已處理，不因改寫時間復活。成功 token 在同一引擎內只消耗一次；符合 Windows 每個 native instance 的一次性語意。

恢復使用現有 ChewingContext 的 chewing_Reset，再重新套用配置及原全半形，保留原詞庫 handle；不重新開啟資料庫、不重啟輸入法。恢復後為當次 APP visit 記錄中文 manualOverride，新 visit 照原 APP 規則。繁簡轉換由 chttrans 管理，不被此流程改動。

desktop_actions.py 的簡體預設使用 Fcitx 原生 chttrans EnabledIM，僅加入或移除 ai-chewing，保留其他輸入法、轉換引擎、Hotkey 與 OpenCC profiles。使用真正的巢狀 a{sv} D-Bus payload，保存後回讀確認；支援 expected_current 衝突檢查。

GUI 呼叫：
- request_input_recovery() → request_id、expires_in_seconds；只代表送出要求，不代表焦點已恢復。
- get_default_simplified(backend) → bool。
- set_default_simplified(backend, enabled, expected_current=None) → 回讀 bool。
backend 需提供既有 Fcitx.call。

## 驗證

- Noble 24.04 libchewing 0.6：19 個實際 addon/Fcitx 事件 recovery cases PASS。
- Host Ubuntu 26.04 libchewing 0.11：相同 19 個 PASS。
- desktop_actions 合成測試各 7 個 PASS（Noble／host）。
- 私人 XDG、私人 D-Bus、私人 Xvfb、短命 Fcitx instance：實際 GetConfig、巢狀 SetConfig 與 readback 驗證 chttrans 開／關保留其他 IM 及所有其他設定，PASS。
- recovery 包含同一 context 指標、合成學習詞查詢、ETen layout/fullshape、terminal APP override、未完成中文與 ASCII、token 重放／到期、符號連結拒讀。
- pinned clean upstream 再產生 source-audit，eim.cpp/eim.h 與實際編譯來源逐位元組相同。
- 使用最小 keyboard-us fixture 的事件測試，不是 GUI／實體鍵盤驗收。未安裝或重啟使用者輸入法。

基準 9fab7e7；整合 parent 僅加入新檔與 prepare_source 尾呼叫，不覆寫 parent 後續詞庫、工程交換、新安裝預設補丁。最終整合套件需由 parent final build 再驗證。

## 參考

Windows 已發布 1.5.0 replay-preferences/src/Recovery.tsx、src-tauri/src/recovery.rs 與 replay-native/tip/src/text_service/recovery.rs、chewing.rs 的30秒安全 gate。libchewing 0.6 chewing_Reset 保留設定/staticData/詞庫 handle；不以 editor 重建取代持久化。
Fcitx 原生轉換原始碼：https://github.com/fcitx/fcitx5-chinese-addons/blob/master/modules/chttrans/chttrans.cpp
