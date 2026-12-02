# Windows 1.3.2 正式版交付驗證

驗證時間：2026-12-02T18:37:00+08:00
使用者已接受黃色提示窗位置預覽，並明確要求發布 1.3.2。此正式版只更新版本、版本鎖檔及日期後重新建置；功能程式與已驗收預覽相同，ZIP 不是預覽版的同一組位元組。

## 實際驗證

- 前一輪相同功能程式的 Windows native 測試：140 通過、0 失敗、0 略過，其中定位 12 項與生命週期 8 項。原始證據見 RUN-20261202-NOTIFICATION-POSITION-132.md；本次版本資訊變更未重跑整套測試。
- 正式版 settings frontend `npm run build` 通過。
- Windows native `cargo build --locked --offline --release --workspace` 通過；preferences `cargo build --locked --offline --release --bin ChewingPreferences` 通過。保留既有 warnings，未擴張功能修改。
- 原生 59 份、設定 33 份 patch 完整重播，與各自 series tree 完全一致；Windows 兩份來源 Check 通過。
- chewing_tip.dll 與 ChewingPreferences.exe 的 FileVersion／ProductVersion 均為 1.3.2。
- 套件封裝、`do_install.ps1 -ValidateOnly` 通過；明確回報 no changes made。沒有安裝、註冊或重啟輸入法。
- Mac 取回後 ZIP CRC、29 項 manifest 雜湊、完整檔案集合、3 個 PE AMD64 標頭均通過；Synology 同步入口寫入後讀回雜湊相同，不宣稱其他裝置完成雲端下載。
- 人工證據僅限使用者對預覽版的回報；未將它擴張為所有應用、多螢幕、DPI 或 Ctrl 加詞均實測通過。

## 來源與成品

- 封裝 root：`58a91965684cc11392845463a1b095e28e5c6c8d`。
- Native：`f192c2b9e0b85c8fb01d5a80441d5c63a168b972`。
- Preferences：`94e1c2f071452b2b55c66a8c73df5adb2a2dd4ee`。
- ZIP：AI-Chewing-Windows-x64-1.3.2.zip，11287091 bytes。
- SHA-256：`48c49f3474546f7f1f30c29167af8df063b56071a9b770be8a7c0b69329ef2a1`。
- Windows：`C:\Users\Defu\Documents\AI-Chewing\1.3.2`；Mac：`/Users/defu/Documents/AI-Chewing/1.3.2/`。
- 同步入口：SynologyDrive-Drive/Codex-Handoff/AI-Chewing/1.3.2。
- Ctrl＋2／3／4／5 成功提示後找不到詞的評估見 `docs/tasks/WINDOWS_CTRL_NUMBER_LEARNING_ASSESSMENT.md`；本次沒有混入該問題的修正。

## 原始證據

本工作樹 `.cache/verification/1.3.2/` 保留完整日誌：

- `native-release.log`：`2786dcd90a3f9ac3275cf5f045578110d298f42ee236efcc851aa047637de940`。
- `package-verification.json`：`9a7704106065d95eb9b0bb22632b91852209f618d95c7220e78cda97683aa63a`。
- `preferences-release.log`：`8cec7770cced264e708a5973d40b467ccf832000be87dc735f31247d2f9cfbbe`。
- `windows-chewing-preferences-replay.log`：`2919b9f93042032b2431621bafe93fc306a59dadff0058cac4e2c26a2b4660da`。
- `windows-chewing-tsf-replay.log`：`e96b7f02cdfa7d23aa7a09fae39154146b4e4c5ce6bf5ee8e1b505cc7802a306`。
