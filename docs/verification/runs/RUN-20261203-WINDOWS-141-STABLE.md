# Windows 1.4.1 正式版封裝驗證

更新時間：2026-12-03T14:22:09+08:00

使用者明確回覆「1.4.1 測試完成，大小可以，請以正式版發布」。以已驗收的1.4.1-dev.1來源提升正式版號，未更改通知、候選視窗或輸入行為。安裝與應用重啟仍由使用者自行執行。Ubuntu已移交獨立對話，沒有在此版本整合Linux變更。

## 來源比對

- 原生由 `cc2cdb74c578069eff149e62b1de45080d8811d5` 提升到 `17193378cbec7203b286a57c412753ca24562e1d`；只改Cargo版本與Windows版本資源。
- 設定由 `cececddda032651ab212fd0d4fac4bdce6087144` 提升到 `7810a9fa22b743249650d22cb98d4553abd68372`；只改套件／Tauri／畫面版本標示。
- 9個版本檔案的前後SHA-256見 `windows-1.4.1/version-only-diff.json`。
- 封裝root為 `ed5166e4f13d50d762ecd6cffa0117d26df2f7aa`；之後只補驗證文件，不改套件功能來源。

## 驗證

| 項目 | 結果 |
| --- | --- |
| 已驗收功能來源的通知／候選測試 | 先前35 PASS、0 FAIL；本次只改版號，未重跑或聲稱新增測試 |
| Native locked offline Release workspace | PASS；既有編譯warnings保留 |
| Preferences locked offline Release及前端build | PASS；既有unused及bundle大小warnings保留 |
| Native完整patch重播 | 69項；tree `d25f9a4d678c49dc3cdc79a527d1749093301cc1` |
| Preferences完整patch重播 | 41項；tree `fdbf6cb8d57e25a33d15b6239439cf8e38e4290b` |
| DLL／設定程式版本 | FileVersion、ProductVersion均為1.4.1 |
| 安裝前ValidateOnly | PASS；沒有執行安裝 |
| ZIP CRC、精確檔案集合、manifest雜湊 | 29項PASS |
| AMD64執行檔格式 | 3項PASS |
| 與dev.1非執行檔／非版本payload比對 | 25項逐位元組相同 |
| 來源空白檢查 | PASS；排除原樣保留的format-patch與原始log，再分別檢查巢狀實際來源 |
| 實機驗收 | 使用者確認dev.1大小可以；正式版只更新版本並重建，沒有宣稱所有應用／DPI／多螢幕均已測試 |

## 套件

- `AI-Chewing-Windows-x64-1.4.1.zip`，11,454,654 bytes。
- SHA-256：`50909b30bd9b8710d0c6615dba9d29eb19a864db8c8ef62e25d4e01cf663853a`。
- 本機交付：`/Users/defu/Documents/AI-Chewing/1.4.1/`；同檔已複製到Synology本機交付目錄並讀回核對。Zbook端同步狀態未查驗。
- 未修改安裝中的輸入法、私人詞庫、Kanata或Mac專案。

本文件記錄發布前驗證；GitHub正式Release及公司主線推送完成與否，須另以遠端API／ref核對，不以本文件存在作為發布證明。原始文字日誌以UTF-8／LF保存，附SHA256SUMS；先前35項測試證據見 `RUN-20261203-WINDOWS-COMPACT-POPUPS-141.md`。
