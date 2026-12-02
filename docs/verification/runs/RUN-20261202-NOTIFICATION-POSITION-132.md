# Windows 黃色提示窗位置修正驗證

驗證時間：2026-12-02T17:57:07+08:00
目標：1.3.2-preview.position.1。Windows 1.3.1 正式版不變，新版交給使用者自行安裝及實鍵驗收。

## 修改與審查

黃色黑字的「英文／注音」窗原為 Notification；舊版 show_message 固定偏移 rect.left+50、rect.bottom+50，持續英文提示不追蹤後續游標。真正英文及注音組字走 TSF composition，這些行為未修改。

現在依提示窗實際尺寸，將其右下角放在文字游標左上方，保留 DPI 縮放後6px間距。螢幕上緣不足則改到文字行下方；兩側皆無空間則隱藏。使用 caret 所屬螢幕的工作區，支援負座標，不沿用舊有 clamp。

可見期間以80ms timer請求非同步唯讀 edit session，最多一個請求待處理。只取得游標座標，不讀取文字；選取 range先Clone再依active end Collapse。未取得有效版面時隱藏，且不修改使用者的 selection。

生命週期區分host暫時隱藏與到期／End；恢復不延長期限。IsThreadFocus、context、Weak與generation檢查防止切換應用後顯示舊提示；COM查詢後重查資格。獨立程式審查已核對這些接線，沒有將此審查視為桌面驗收。

## 本輪實際執行

- Windows native：`cargo test --locked --offline --workspace`，140通過、0失敗、0略過。包含新增定位12項、生命週期8項。
- Windows native Release：`cargo build --locked --offline --release --workspace` 通過。
- Settings frontend：`npm ci --offline --ignore-scripts`、`npm run build` 通過；沿用鎖檔，未更新相依版本。
- Windows preferences Release：`cargo build --locked --offline --release --bin ChewingPreferences` 通過。此處只有版本與對應共享crate lock更新，未重跑無變更的設定功能整套測試。
- 原生58份、設定32份patch，在新的一次性Git副本完整重播；tree與manifest相同。
- Windows來源Check與封裝檢查通過；`do_install.ps1 -ValidateOnly` 明確回報 no changes made，沒有註冊或安裝。
- DLL與設定EXE的 FileVersion / ProductVersion皆為 `1.3.2-preview.position.1`。
- 保留原有unused及linker提示；沒有將提示冒充編譯失敗或擴張修改其他功能。

## 來源與成品

- package root：`4ab4d07`；native：`467cbc4`；preferences：`06b6289`。
- native tree：`0651bf52c10fedfc1309936f8a893e65b69e4cba`。
- preferences tree：`ec18e433bc15596d86e59291bc51ce92551a26f5`。
- Windows隔離來源：`C:\Users\Defu\Documents\gis-code\chewing-kanata-lab\.cache\notification-132`。
- Windows成品：`C:\Users\Defu\Documents\AI-Chewing\1.3.2-preview.position.1`。
- ZIP：`AI-Chewing-Windows-x64-1.3.2-preview.position.1.zip`，11108568 bytes。
- SHA-256：`9237a542227a9b5736427683e040c441541523891f1debb5d56b36aef731c099`。
- Mac取回後ZIP CRC、29項manifest雜湊、完整檔案集合及3個PE AMD64標頭均通過。同步入口寫入後重新讀回校驗一致；不宣稱Zbook已完成雲端下載。
- Mac交付：`/Users/defu/Documents/AI-Chewing/1.3.2-preview.position.1/`，同步入口為 SynologyDrive-Drive/Codex-Handoff/AI-Chewing/1.3.2-preview.position.1。
- WorkstationX共用root仍為乾淨main `4e2fc65`；兩個既有nested checkout保留，不切換他人工作分支。新成果保存在隔離fix分支，沒有main合併、push或Release。

## 人工待測

Word、記事本、Terminal、瀏覽器的黃色窗跟隨、是否遮住文字、換焦點、捲動、左側負座標螢幕與不同DPI：NOT_RUN。英文／注音組字、F長按、Shift+F及選字仍由使用者實機確認。自動測試沒有執行上述GUI流程，也沒有代使用者安裝／重啟輸入法。

## 證據

完整原始log保存在本工作樹 `.cache/verification/1.3.2-preview.position.1/`；下列摘要記錄其SHA-256，未編造測試輸出。

- `native-release.log`：`509039ca06dbd4f88f0c9c54bc05943adfb5557286c8e9cd0e9aa92c4114825c`
- `native-tests.log`：`784510f1ba65e5b4b5d42927f2e998f7b143d27c3aa7793b401fe99e84ec225a`
- `preferences-release.log`：`cb113eee943b10dfca864c9a8fb87992956a00c0169007ce68177223ae842a78`
- `windows-chewing-preferences-replay.log`：`a8c61145aeb41a64a8f14377670f38949309752d4eb7334ef7937ebd0ccaf8a3`
- `windows-chewing-tsf-replay.log`：`ff306930263964e7daa36b90ef1e649d44032bdd064dc9f652560ea0830bb717`

API核對：[GetTextExt](https://learn.microsoft.com/en-us/windows/win32/api/msctf/nf-msctf-itfcontextview-gettextext)、[RequestEditSession](https://learn.microsoft.com/en-us/windows/win32/api/msctf/nf-msctf-itfcontext-requesteditsession)、[IsThreadFocus](https://learn.microsoft.com/en-us/windows/win32/api/msctf/nf-msctf-itfthreadmgr-isthreadfocus)。
