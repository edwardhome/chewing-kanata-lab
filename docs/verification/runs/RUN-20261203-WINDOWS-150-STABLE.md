# Windows 1.5.0 正式版封裝驗證

更新時間：2026-12-03T16:44:07+08:00

使用者回覆「可以 沒問題 請直接幫我推進並發布」，授權將先前交付的1.5.0-dev.1功能來源提升為正式1.5.0、整合主線與發布。安裝仍由使用者自行操作。本次沒有安裝／註冊／重啟輸入法，沒有修改Kanata、私人詞庫、Mac或已移交的Linux工作。

## 來源與修正範圍

- 封裝root：`fd8a12a2cc1f57f6a01d9421121023369c85e780`；之後只更新本驗證紀錄與發布說明，不改功能來源。
- 原生：`5891c264d0d3bdaf862d72af14f03cddac9b8483` → `b34bf59a692f5ddf641b4cacbcd1a06b3ca7c155`；只改3個Cargo／Windows版本資源檔案。
- 設定程式：`d40a28d8ad7bcb979d35e6b26bec268aa94cdd11` → `72a0158f82d7b00510a6d43040c1c19397bf2b60`；更新6個套件／Tauri／畫面版本檔案，並修復以下鎖檔紀錄。
- 封裝檢查發現舊版以字串替換修改產品版號時，誤改`package-lock.json`內的`loose-envify`版本與`@jridgewell/trace-mapping`的`sourcemap-codec`需求。現在分別還原為實際安裝／原tarball的`1.4.0`及`^1.4.14`；resolved URL與integrity未變，未升級第三方套件。
- 乾淨離線npm安裝及前端build通過；兩筆修復紀錄與實際套件metadata一致。
- `policy-core`相對測試版封裝來源`06919d99d8f7fe696b930ccc6bb9cc8d57b358f3`逐檔沒有差異。原生／設定的輸入實作檔案沒有改動，英文詞表、排序與中文路徑保持原樣。
- 詳細9個檔案前後雜湊及來源等價範圍見`windows-1.5.0/version-and-lock-diff.json`、`source-equivalence.json`。

## 已執行驗證

| 項目 | 結果 |
| --- | --- |
| 相同功能來源的policy-core驗證 | 先前238 PASS、0 FAIL；本輪未重跑或累加，證據見1.5.0-dev.1紀錄 |
| 工程／中文候選保護 | 沿用先前1,404組查詢、1,307個既有候選內容及順序比較；相關功能來源不變 |
| 乾淨npm離線安裝 | PASS；165個套件安裝，沒有變更依賴tarball |
| Native locked offline Release workspace | PASS；保留既有warnings |
| Preferences locked offline Release、前端build | PASS；保留既有unused／bundle大小warnings |
| Native完整patch重播 | 71項，tree `9121a5afcccf8f467e1f15168f30fed3bd7e1efa` |
| Preferences完整patch重播 | 43項，tree `30632d5f12e4b9394a1c934999235e22ff67532c` |
| DLL／設定程式版本 | FileVersion與ProductVersion均為1.5.0 |
| 安裝前ValidateOnly | PASS；未執行安裝變更 |
| ZIP CRC／精確檔案集合／manifest | 36項雜湊PASS |
| AMD64執行檔格式 | 3項PASS |
| 與dev.1靜態payload比較 | 排除3個執行檔與version.json後32項逐位元組相同，包含全部英文詞表及授權 |
| X槽副本 | `X:\AI-Chewing-Windows-x64-1.5.0.zip`，複製後重新計算SHA-256一致；臨時複製工作已移除 |
| Synology本機副本 | 雜湊一致；Zbook同步狀態NOT_VERIFIED |
| 正式版實機安裝／逐應用鍵盤測試 | 本輪NOT_RUN；使用者已授權發布，不宣稱重建ZIP已另做完整實機驗收 |

## 套件與AGY協作

- ZIP：`AI-Chewing-Windows-x64-1.5.0.zip`，11,677,498 bytes。
- SHA-256：`b4252be516a3fdc55cc3ce706d6c514390558f673e3dcb887c4ebdf156c1cb33`。
- 原測試ZIP仍保留，SHA-256為`99fc28d16506f2c516b2302e894b1e04a1504e3a985dba0874d5530945c2401a`；不將正式重建ZIP描述為相同檔案。
- 本機交付：`/Users/defu/Documents/AI-Chewing/1.5.0/`，同檔存入Synology交接資料夾及WorkstationX的X槽。
- AGY沿用既有對話`7985cc74-9748-47c7-9417-393122184633`，訊息`ckai-release-150-acceptance-notes-20261203-01`收到真實REPLIED，協助發布摘要與能力範圍檢核。沒有為本次發布重啟AGY或另建Session。
- AGY本次僅提供文字審查，不是工程worker執行或獨立Verification；建置、封裝及本報告驗證由Codex執行。原始回覆保留於`agy-release-review.json`；後續發現的兩筆鎖檔問題由Codex查核修復，未聲稱AGY已審查該修復。

本文件記錄發布前驗證。GitHub Release、遠端main與tag必須另以API／遠端refs查證，不能由本報告存在推定成功。發布說明見`docs/releases/WINDOWS-1.5.0.md`；原始文字證據以UTF-8／LF保存並附SHA256SUMS。
