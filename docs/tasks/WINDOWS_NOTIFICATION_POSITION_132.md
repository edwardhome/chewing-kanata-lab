# Windows 黃色狀態提示窗定位

目標版本：1.3.2-preview.position.1。使用者要求黃色黑字的「英文／注音」浮動小窗移到目前游標左上方，避免遮住正在輸入的文字。這是狀態提示窗；實際英文／注音組字與候選字流程保持不變。

以 Windows 1.3.1 驗收來源為基準，工作分支 fix/notification-position-1.3.2；沒有整合詞彙卡 v2。Windows 共用目錄保留乾淨 main；本次隔離來源放在其 .cache/notification-132。

顯示行為：依游標所屬螢幕的 DPI 與提示窗實際尺寸，以視窗右下角對齊游標左上方並保留間距。上方不足則放到輸入行下方；上下都不足則隱藏。工作區支援負座標多螢幕，不使用舊有會跨螢幕的偏移 clamp。

可見期間每 80ms 請求一次非同步 TSF 唯讀 session，最多一個尚未完成請求。只讀取選取範圍座標，不讀文字；Clone range 後依 active end Collapse，絕不修改宿主 selection。零寬正高 caret 有效；無版面、不可見、裁切或全零矩形時隱藏。

失去執行緒焦點、換 context、到期或 End 都停止顯示。Host 暫時 Show(false) 與 terminal end 分開處理；Show(true) 只能在原期限內恢復。Weak、generation 及回呼後的焦點檢查拒絕遲到的 callback，避免舊通知復活；不以持續定位延長顯示時間。

本輪只交付供使用者安裝測試，不安裝、不重啟輸入法、不合併 main、不推送或新增 Release。原生編譯、headless 測試與套件驗證記錄另存 docs/verification/runs/；真實應用畫面與實鍵測試由使用者進行。
