# Linux 使用者與工程管理詞庫後端

驗證時間：2026-12-04T15:48:48+08:00

## 範圍

- 新增 Python 標準函式庫後端 `packaging/linux/ubuntu24/ai_chewing_lexicon.py`，沒有網路與第三方 Python 依賴。正式 API 為 `ManagedLexiconStore` 的 status/load/preview_edit/preview_import/approve/discard/rollback/set_enabled/export。
- 格式與欄位驗證對照 Windows `v1.5.0` 的 shared_lexicon、unified_sqlite、unified_management；沿用相同 entry_id SHA256 規則、SQLite application_id 0x4149424c／user_version 1、metadata/entries/relations 三表。既有 Windows 正反 fixture 與 identity golden values 直接作為測試。
- 新增、修改、刪除、合併／全量取代匯入均先產生唯讀預覽。來源自稱 approved 仍不部署，只有同一後端 instance 保存的單次 token 可以核准；核准比較目前 revision，並行修改後預覽失效。
- 衝突預設保留本機，choose_incoming 只能選本次已列出的衝突。大小寫相同讀音但不同 identity 另列 case_collisions，沒有悄悄合併。
- SQLite 保留中文／工程等價關聯；選取匯出／匯入包含關聯閉包。有關聯拒絕輸出成舊版 JSON，避免靜默遺失。編輯保留原有關聯；刪除明確移除相關關係。
- 單一 active.json 原子更新包含 enabled/revision/value/checksum，候選與管理內容不分次更新。SHA256 快照回復、啟用／停用都比較 revision；備份通過完整 schema/checksum 才可讀取回復，兩份壞掉不覆寫。最多保存 1,024 個內容快照。
- 管理目錄與檔案拒絕符號連結；沒有發現或開啟 native Chewing 的 userphrase.sqlite/dat。這是獨立管理副本，不是原生私人詞庫同步／移轉，回復不碰原生學習資料。

## Runtime 與實測

- 工程管理詞以完整輸入碼、不分 ASCII 大小寫精確查找，在原有個人與內建工程候選之後、常用英文之前填剩餘名額。原文第一且須明確選取。Focus／設定重載管理索引，不重啟輸入法。
- C++ 以 SHA256 校驗 active 的 value 及每筆 identity；本機核准標記、大小限制、資料類型、工程讀音均檢查。不是來源檔內 review 標記觸發部署。載入失敗保留執行中最後有效索引；新啟動僅採有效備份，否則沒有管理候選。
- 管理中文 exact reading 查詢已加到 lexicon API，但本提交尚未把它接入原生候選 UI；中文可選輸入由後續整合獨立驗證，不能以後端查詢通過代稱完成。
- Ubuntu 24.04 Noble PRoot 與 Ubuntu 26.04 主機：各 26 項 Python 後端測試 PASS。SQLite 在記憶體驗證，不連到任何 live 私人檔。
- C++ runtime：3 組索引契約與 SHA256 空字串／abc／百萬 a 已知值 PASS（host 與 Noble）。
- Release addon build PASS；3 項真 addon 工程候選 E2E 在 Noble 與 host 執行 PASS：核准後明確選取、停用於 focus 生效、壞重載保留最後有效索引。
- 主機執行 Noble 編譯的同一 addon E2E binary，使用主機 runtime；沒有安裝開發套件。
- GUI、實體鍵盤、中文候選 UI、Windows 實際開啟此 Linux 匯出的檔案均 NOT_RUN；沒有把 fixture/schema 比對說成跨機 GUI 驗收。

## GTK 使用方式

`ManagedLexiconStore(root)` 不建檔，root 請指定 `$XDG_DATA_HOME/ai-chewing/managed-lexicon`。保留同一個 instance。`preview_*` 回傳 token/base_revision/value/conflicts/case_collisions；取消呼叫 discard(token)。核准呼叫 approve(token)。`status()` 包含 revision/enabled/count/has_previous/recovered。

匯出回傳 bytes，由 GTK 的明確另存新檔操作寫入；後端不自行覆寫使用者選擇的來源檔。所有錯誤 `LexiconError` 為靜態繁中訊息，不印私人內容。
