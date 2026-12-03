# Windows 1.4.0 正式版交付驗證

驗證時間：2026-12-03T11:55:51+08:00

使用者已完成 Windows 1.4.0-dev.2 測試，明確授權升格正式 1.4.0、發布 GitHub、更新 WorkstationX 共用 main 並推送公司遠端。現有遠端實際名稱為 `company`，不是訊息中的 `commpany`；沿用原設定，不新增或修改連線網址。

## 已驗證的來源與套件

| 項目 | 結果 |
| --- | --- |
| 封裝 root | `a3efae37996271dd7937fcdbdb87bd2870f01898` |
| Native | `8d373a25be4a139fa09bc78d0a00260fe8ac2be7` |
| Preferences | `58b97a14d77f155d35d24184589a0b78be65343b` |
| 開發分支 | `release/windows-1.4.0` |
| ZIP | `AI-Chewing-Windows-x64-1.4.0.zip` |
| 大小 | 11,095,674 bytes |
| SHA-256 | `dcb147d404efa9d2ccc19a4440f9c1afce177c63ecbdc4cc401cd6da45ced9db` |

Windows 套件在 `Documents/AI-Chewing/1.4.0`，本機交付 `/Users/defu/Documents/AI-Chewing/1.4.0/`，同一 ZIP、SHA256SUMS 與安裝說明已複製至 Synology 本機 `Codex-Handoff/AI-Chewing/1.4.0/` 並讀回核對。Zbook 同步是否完成未查驗。

## 版本升格與驗證範圍

- 對照已驗收 dev.2，Native 只改 Cargo 版本／鎖檔與版本資源；Preferences 只改套件、鎖檔、Tauri 與前端顯示版本。逐檔比對確認差異完全等於預期的版本字串替換。Root 的政策核心、資源、安裝腳本等功能程式沒有變動。
- Windows native 與 Preferences 的離線 locked Release 編譯通過；前端 build 通過。保留既有編譯及前端 bundle 大小 warnings，未為此擴張功能修改。
- Native 全部 67 patches 重播後 tree `e12460bb98a6123dfe2c4747a905758f8aa3b002`；Preferences 全部 39 patches 重播後 tree `e8b9aaeb5f494e0ed416fb09b1a1654b6200617f`。Windows 兩份來源 Check 通過。
- DLL 與設定程式 FileVersion、ProductVersion 都是 1.4.0；套件 `ValidateOnly` 通過，明確未做安裝變更。
- ZIP CRC、29 項 manifest 雜湊、精確檔案集合及 3 個 PE AMD64 均通過；25 個非程式、非版本資料檔逐位元組等同已驗收 dev.2。
- 相同功能來源已有 167 項 Windows 原生／公開字典測試通過，以及 228 項政策核心測試通過。此輪僅調整版本，沒有重跑整套測試，也沒有對新正式包額外執行安裝或實機重測。不能把新 ZIP 稱為使用者測過的同一組位元組。
- 第一次前端傳輸附帶 AppleDouble `._dist`，來源乾淨檢查在建置前將它攔下。已把該檔與生成的 dist 移至唯一暫存備份，再以不含額外中繼資料的封裝傳輸，最終建置來源乾淨。沒有刪除使用者未提交檔案。

前一輪完整功能驗證見 [dev.2 驗收](RUN-20261203-F-REENTRY-1402.md) 與 [輸入／詞庫驗證](RUN-20261203-INPUT-REFINEMENT-140.md)。本輪證據位於 `windows-1.4.0-release/`，文字以 UTF-8／LF 保存，SHA256SUMS 對應存檔內容。

## 發布與共用工作目錄規則

GitHub 發布目標為 `edwardhome/chewing-kanata-lab`、正式 `v1.4.0`。公司與 GitHub main 採 fast-forward，不覆寫遠端獨立提交；公司 remote 連線資料不寫入此報告。Root main 更新時也須核對兩個巢狀來源與 patch series，保留它們的產品整合歷史，不切回歷史上游 main。最終 refs、Release 狀態與資產 digest 另外於實際推送後查驗。

AGY 沿用既有 WorkstationX 程序完成唯讀發布文字審查，訊息 `ckai-release-140-review-20261203-01` 為 REPLIED。其意見已用於區分既有自動測試、版本重建與人工驗收，以及註明 Ctrl＋數字僅保存原生中文詞組；不是 AGY 實作或工程驗收結果。

沒有安裝、註冊或重啟輸入法，沒有變更 Kanata、私人詞庫、Mac 或 Linux 開發來源。密碼欄維持既有安全限制。自動學習統計衝突另存 history-pending、舊 v3 詞庫不轉換等限制見 [正式版說明](../../releases/WINDOWS-1.4.0.md)。
