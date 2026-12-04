# Linux 常用英文詞庫對齊 Windows 1.5.0

驗證時間：2026-12-04T15:33:28+08:00

## 來源與行為

- 從 Windows 正式 tag `v1.5.0`／`70e1187ed247692a3843595576c852bbc2d1b0dc` 唯讀複製現成公開資源，沒有重新下載或重新生成。
- `words.tsv` 共 50,000 筆、736,383 bytes，SHA256 `17a0ac8495e6208b530d36e3f8db8750cfc11d5adbb152d24be67ded3d614cd9`；整個 `common-english/` 的來源、manifest、SCOWL、wordfreq 與 CC BY-SA 4.0 授權一併保留。
- Windows 相同大小寫／前綴規則：至少兩個純字母，僅小寫／首字大寫／全大寫；保留精確原始字首，只補更長的字。混合大小寫識別字、數字、符號不使用常用英文補全。
- 原文第一，個人與工程候選保留既有相對順序，常用英文僅填剩餘空位，最多八個額外候選。以 Tab 選擇、Enter／Space 明確採用，沒有自動改字。
- 維持既有中文模式 Shift＋字母入口；直接英文模式維持直接輸出，F 手勢未修改。
- 缺少、截斷、超量、亂序、重複排名、錯誤字元／長度等 TSV 拒絕整份載入，不保留半份或舊常用詞庫。這是格式驗證；發行 manifest 另做 SHA256 驗證。
- 原有 EngineeringLexicon API 會回傳與 raw 相同的項目；此次將 raw 排除，因 ASCIIComposition 已在第一項保留，避免占用八個額外名額。既有化學測試同步驗證不重複 raw，H2O／H2O2 精確比對保留。
- 正常 setConfig 入口補 `loadFeatureConfigs()` 讓開關立即生效；原有 populateConfig 的雙 Shift 重置不變，活動 F snapshot 不變。

## 實際執行

- Ubuntu 24.04 Noble PRoot：Release addon 建置 PASS；4 組詞庫契約 PASS；6 項真 addon E2E PASS。
- Ubuntu 26.04 主機：本機編譯 4 組詞庫契約 PASS、既有工程詞庫 3 組 PASS；執行 Noble 編譯的相同 E2E binary 對主機 libchewing/Fcitx runtime，6 項 PASS。
- 4 組契約包含全 50,000 筆格式、所有 676 個二字母前綴與取樣長前綴，共 2,839 個獨立全掃描 oracle 比較；另驗證頭尾、hello、排名／大小寫、去重／八個額外名額與損毀拒載。
- 6 項 E2E：原文 Enter 不擴寫、Tab＋Enter 明確選取、編輯重設與 Escape、切焦點不重放、直接英文 hello 直接輸出、設定開關停用立即生效。
- 契約以 `-O1 -Wall -Wextra -Werror` 編譯；主機 GCC 15 在既有 JSON variant export 的 `-O2 -Werror` 發出 maybe-uninitialized，故改 O1 執行契約。Release addon 仍是 Noble CMake Release。
- 日誌見 `linux-common-english/`。真實 GUI／實體鍵盤／跨桌面應用為 NOT_RUN，沒有安裝、重啟或讀取私人詞庫。

## 整合與可重用測試

包必須完整放置 `policy-core/resources/common-english/` 到 `libai-chewing.so` 相鄰的 `resources/common-english/`；不可只打包 TSV 而遺漏授權。loader 不讀使用者輸入或私人庫做常用詞來源。

```
bash adapters/fcitx5/ubuntu/test_common_english.sh <generated-source> <build> <new-test-home>
```

腳本以隔離 home 執行；host 沒有 Fcitx development headers 時，先在 Noble 編譯，之後將同一 `test-common-english` binary 於 host 用另一個全新測試 home 執行。
