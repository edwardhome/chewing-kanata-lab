# AI新酷音 Ubuntu 24.04 AMD64 預覽版

目前測試更新：**1.4.0-dev.ubuntu.1**。整合先前 Linux dev.ubuntu.2／3，以及 Windows 1.4 F 行為契約的 Linux 實作。桌面實鍵仍待驗收。

## 下載與升級

[GitHub 測試版](https://github.com/edwardhome/chewing-kanata-lab/releases/tag/v1.4.0-dev.ubuntu.1) 提供壓縮包、`SHA256SUMS.txt` 及測試說明。先驗證雜湊再解壓縮，詳細步驟見包內 `README.txt` 或 [安裝與測試說明](PREVIEW_README.txt)。

已安裝舊版時，先用舊包執行 `python3 install-preview.py remove`，再於新包以一般桌面使用者執行 `python3 install-preview.py install`。安裝器保留詞庫與設定，不啟動或重啟 Fcitx5；使用者儲存工作後自行切換。舊測試包保留，可依同樣方式回復。

## 本次更新

- F keydown 可撤回預覽；標準注音中文模式的安全映射鍵可提前進層，U／M 保留延遲。Shift＋F、英文及其他配置的原規則保留。
- 孤立 ㄑ 可重用；空手放開只有一個 ㄑ，第一個實際映射符號才撤回該讀音。完整音節、中文前綴與游標保存；使用後刪空不補 F。
- 170 筆公開工程／英文／字母／化學式資料，原文優先，數字化學式精確匹配。中文原生候選與英文工程候選分開。
- 既有 APP 規則、自訂 F 映射與選用的本機 Ollama。Ollama 預設關閉，採納時原文與後綴依正確順序提交，晚到回覆在輸入變動／焦點或物件失效後丟棄。
- 安裝器真正部署版本專屬詞彙、翻譯、圖示及更新檢查工具；所有資源納入校驗，不覆寫私人詞庫或個人詞彙檔。

## 平台與驗證邊界

主要目標是 Ubuntu 24.04 AMD64，於 Noble PRoot 使用者空間編譯；WorkstationY 主機為 26.04。PRoot 不是原生 24.04 桌面。

Linux 使用獨立 `ai-chewing/userphrase.sqlite` 與 Fcitx5 原生設定，不套用 Windows v4 CSV 遷移、Windows 設定頁與游標提示窗。原生中文加詞持久化、真實 Ollama、Wayland／X11 及實體鍵盤驗收另列，不能稱作 Windows 全功能對等。

26.04 的 libchewing 0.11 合成測試仍會記錄預覽詞庫載入訊息；斷言通過不代表該訊息已排除。完整結果見 [本次驗證](../../../docs/verification/runs/RUN-20261203-UBUNTU-140-PREVIEW.md)。

## 可重用建置與測試

在已備齊依賴的 Ubuntu 24.04 AMD64 中，準備固定上游 `fcitx5-chewing` 5.1.1、提交 `918156ad0157da66a8fd1afff5fbcad40e38a85b` 的乾淨獨立 checkout：

```sh
bash packaging/linux/ubuntu24/test_headless.sh /path/to/upstream-copy /path/to/new-build
bash packaging/linux/ubuntu24/package_preview.sh /path/to/new-build /path/to/upstream-copy /path/to/new-package
python3 packaging/linux/ubuntu24/test_installer.py /path/to/new-package/AI-Chewing-Ubuntu24.04-amd64-1.4.0-dev.ubuntu.1/install-preview.py
```

安裝器測試須以非 root 執行，所有操作均落在臨時 bundle 與 HOME。`test_headless.sh` 僅將建置產物放入 staging，不安裝系統輸入法。正式包附完整修改後上游來源與授權。
