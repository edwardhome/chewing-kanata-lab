# Linux APP 實機辨識診斷與英文／希臘詞彙操作

更新時間：2026-12-07T11:19:37+08:00

## 使用者實測回報

使用者已安裝 1.5.2-dev.ubuntu.1，回報完整設定頁出現且可用、整體可用；APP 自動切換仍未生效。這不是 APP 功能驗收通過，也不代表所有桌面／實體按鍵情境全面驗收。本輪未發布正式版，沒有改寫已交付 tar 或現用設定。

唯讀確認 live Fcitx PID 205265 載入 previews/1.5.2-dev.ubuntu.1/libai-chewing.so，module SHA256 與交付版本相同：db31d79ec0492ddc38dce2b1373c636b5d57b59f571def2fbb9f2ca44c306434。EnableAppInputRules=True、EnableCapsLock=False，使用者已儲存 Ghostty／Files 等英文規則。未讀取私人詞庫。

## APP 切換根因

本機 Fcitx 5.1.19 的 DebugInfo 顯示 Wayland 僅有一個 input context，program=gnome-shell、frontend=ibus。沒有 Ghostty／Files 各自的 input context。先核對官方 DebugInfo 實作只列 context metadata，才執行唯讀查詢；未開啟按鍵／組字記錄。

[GNOME 50.1 inputMethod.js](https://github.com/GNOME/gnome-shell/blob/50.1/js/misc/inputMethod.js#L67) 明確以 gnome-shell 建立共用 IBus context。現有 APP policy 只讀取 ic->program()，因此目前桌面路徑不能匹配 Ghostty／Files。不能把 gnome-shell 直接列為終端機別名，否則可能讓所有應用都套同一規則。

既有 TestIC pipeline 直接提供各 APP 名稱，未涵蓋 GNOME 共用 context；設定的 D-Bus／GTK 17 項只證明 GetConfig／Apply／Reload 往返，不證明真實前景應用可辨識。

現場 Kimpanel 92 的 org.fcitx.GnomeHelper 只有 LockXkbGroup 方法；impanel 接口只有候選／位置資料。沒有可直接讀取的 APP ID 介面。GNOME Introspect.GetWindows 包含視窗標題且有呼叫端限制，不使用它讀取使用者視窗內容，也不繞過權限。

官方資料：
- https://github.com/fcitx/fcitx5/blob/5.1.19/src/modules/dbus/dbusmodule.cpp
- https://github.com/GNOME/gnome-shell/blob/50.1/js/misc/inputMethod.js
- https://github.com/GNOME/gnome-shell/blob/50.1/js/misc/introspect.js

## 接續修正方案（尚未實作）

最小完整方案為獨立、可選的 GNOME APP 辨識擴充，不改 Kimpanel。以 Shell.WindowTracker.focus_app.get_id() 及 notify::focus-app 提供 APP ID、遞增序號及可用／鎖定狀態，不讀標題或文字。

Native 僅對 ibus + gnome-shell 使用該辨識結果；其他 frontend 維持原 program。D-Bus owner 必須與 org.gnome.Shell 相同，owner 改變／停用立即失效。不能只在 activate 換一次 ID：共用 context 重用或沒有重新聚焦時仍須更新 visit；手動 override 必須使用解析後 ID。保留組字、F 手勢、Caps 優先與敏感欄位保護，過期非同步回覆不得覆蓋新狀態。

必要測試包含共用 context 切換 APP、FocusIn 與訊號次序顛倒、快速 A→B→A、同 APP 手動模式、bridge 中斷／鎖定、組字與 F 手勢，以及實際 Ghostty／Files 桌面驗收。

這份方案尚未實作、安裝或啟用，APP 自動切換仍是待修項目。本輪沒有變更全域 GTK_IM_MODULE、現用 Kimpanel、GNOME 或 Fcitx。

## 新增自己的英文詞彙或希臘字母

內建常用英文資料保留；一般英文單字、縮寫與符號都可新增到「工程詞彙」，不必修改內建 50,000 筆資料。

1. 開啟 AI新酷音設定 → 工程詞彙。
2. 按「載入自訂工程詞彙」，再按「新增」。
3. 填輸入碼與候選文字；註解可選填，無中文別名保留 []。
4. 按「確認」，再按本頁「儲存詞彙」。不是只按視窗下方一般「套用」。
5. 儲存會要求引擎重新載入；若頁面顯示載入失敗，保留錯誤訊息，不將存檔成功當已生效。

範例：

| 輸入碼 | 候選文字 |
|---|---|
| alpha | α |
| beta | β |
| alphaup | Α |
| cfd | Computational Fluid Dynamics |

輸入碼為 2–64 個可見 ASCII 字元，匹配不區分大小寫；若要固定區分希臘大小寫，使用不同輸入碼，例如 alpha／alphaup。內建已含 lambda → λ、omega／ohm → Ω，不必重複新增。

使用方式：在注音模式按 Shift+A 開始英文組字，再輸入 lpha，按 Tab 或下方向鍵選到 α，再按 Enter 送出。原始 Alpha 是第一候選，單按 Enter 不會擅自換成 α。純英文直輸模式沒有這組英文詞彙候選；如果希望直接用按鍵打符號，可在 F 分層鍵盤點選鍵位、填入一個希臘字母、確認後按「套用」，會替換該 F 鍵的原輸出。

可以用「匯入 JSON／TSV」批次維護；確認匯入預覽後仍須按「儲存詞彙」。沒有修改或匯入使用者目前的詞彙。

## 新增實證

使用人工建立的獨立詞彙／HOME，對同一版引擎物件與資源驗證：
- alpha → α。
- beta → β。
- 內建 lambda → λ。
- 內建 omega → Ω。
- cfd → Computational Fluid Dynamics。

每例都驗原文先顯示、候選存在、未選取不送出、Tab 明確選取與 Enter 正確送出。Noble 24.04 與 Ubuntu 26.04 各 5 PASS。這是 headless 引擎驗證，不是代替使用者實際鍵盤操作。

第一次 probe 沿用舊 helper 只送 key-down，cfd 的 F 缺少 key-up，導致 F 手勢仍持有而不能按預期展示候選。修正 probe 成對送 down/up 後全數通過，未修改產品程式；保留失敗日誌以區分測試 fixture 與產品修正。

證據與可重用 probe 在 linux-app-runtime-diagnosis/；實際工作路徑 work/linux-app-runtime-diagnosis。未安裝、未重啟、未讀寫私人詞庫；包與程式碼維持 1.5.2-dev.ubuntu.1。
