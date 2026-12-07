# Linux 1.5.2-dev.ubuntu.1 最終封裝驗收

更新時間：2026-12-07T10:40:39+08:00

## 交付

- 分支：fix/linux-151-install-app-f。
- 包來源提交：3c6a0bdcd738306ac52aaefd71be68a1e7065cb9。
- 安裝包：/home/defu/Documents/project/releases/AI-Chewing/1.5.2-dev.ubuntu.1/AI-Chewing-Ubuntu24.04-amd64-1.5.2-dev.ubuntu.1.tar.gz。
- 大小：715750 bytes。
- SHA256：b88a29141194b3f6cfc5f2f8781881ca018eb38546fddb80aaea7f56d559f5fd。
- module SHA256：db31d79ec0492ddc38dce2b1373c636b5d57b59f571def2fbb9f2ca44c306434。
- 61 個 manifest 檔案全部通過；解開外層 tar 後逐一核對與交付目錄 bytes 相同。
- 對應來源 tar 的 47 個檔案逐一與 final-v2 生成來源相同；module 與完成雙環境 32 組測試的 binary 完全相同。
- resources/BUILD_COMMIT 與 VERSION 核對一致。ELF AMD64，Noble Release 建置。

## 包級驗證

使用實際最終 tar 解出的 bundle，未以早期候選或 synthetic 新包取代。

| 測試 | Ubuntu 26.04 host | Ubuntu 24.04 非 root PRoot |
|---|---:|---:|
| 最終包安裝器 | 52 PASS | 52 PASS |

每組都指定已保存的真 1.5.0／1.5.1／1.4.0-dev.ubuntu.3／dev.ubuntu.4 歷史 bundle，驗證升級、同包重試、備份、rollback、拒絕覆寫及資料 sentinel 保留。先前 helper 測試不替代這次最終包級結果。root 最後只將全新安裝與設定入口成功提示改為繁體中文，已包含在本包與這兩組結果中。

最終包在真 live 桌面環境僅執行 check：正確辨識目前註冊 1.5.0、可直接升級、保留既有相容 Kimpanel 的預計操作；check 沒有啟用面板或輸入法。三註冊、原生設定、profile 與 APP 設定檔存在狀態／hash 前後不變。PID 121718 仍載入原 1.5.0 module。未讀取私人詞庫。

設定與引擎明細見 RUN-20261207-LINUX-152-FIXES.md、RUN-20261207-LINUX-APP-SWITCH.md、RUN-20261207-LINUX-INSTALL-UPGRADE.md。證據在 linux-152-fixes/packaged-installer-*.log、package-verification.json 與 real-installation-readonly-check.log。

## 使用者安裝與驗收

在 WorkstationY 執行：

~~~sh
cd ~/Documents/project/releases/AI-Chewing/1.5.2-dev.ubuntu.1/AI-Chewing-Ubuntu24.04-amd64-1.5.2-dev.ubuntu.1
python3 install-preview.py install
~~~

不用 sudo，不要先移除舊版。確認顯示已升級與版本號；儲存工作後登出再登入，確認選取 AI新酷音（Ubuntu）。從 Fcitx 原生設定的「開啟完整設定（APP／F 分層／詞庫）」或應用程式選單「AI新酷音設定」進入「應用程式」頁。

優先測試：升級後仍選得到 AI 新酷音；可新增／編輯終端機與檔案總管並套用；注音模式中 Shift＋字母開始英文組字、放開 Shift 再長按 F 能進符號層且保留英文。也保留既有標準鍵盤「測試」、雙 Shift 與游標旁候選框驗收。

本次未安裝或重啟 live 輸入法；未 merge main、push、tag 或發布 Release。使用者桌面安裝、實體鍵盤、實際 APP 行為均 NOT_RUN。本提交只補封裝驗收文件，不重建或改寫已核驗 tar。
