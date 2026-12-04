# Linux 自訂工程詞彙交換驗證

更新時間：2026-12-04T16:22:30+08:00

## 範圍與來源

- 純 Python backend；不讀取安裝設定、私人詞庫，不寫檔、不安裝、不啟動輸入法。
- Windows 參考：policy-core/src/user_engineering.rs，Mac repository HEAD `70e1187ed247692a3843595576c852bbc2d1b0dc`；來源檔 SHA256 `f9cb5a1bfacc07b676d03802d41648ec0cb15cdaa0bfcba05467c6eed02dd931`。
- 驗證契約及 `ENGINEERING_TEXT_TEMPLATE` 依 MIT 原始碼移植，範本逐字保留。
- 中文別名僅儲存交換資料，沒有注入原生中文候選。官方範本中的歷史匹配敘述不代表 Linux runtime 已啟用；設定介面應另顯示此平台限制。

## API

`packaging/linux/ubuntu24/resources/engineering_exchange.py`：

- `parse_import(bytes)`：Windows v1/v2 JSON、Linux v1 JSON、3/4 欄 TSV，傳回 Linux v1 document。
- `make_term(input, output, annotation='', zh_aliases=None)`：產生 canonical Linux row，供 GUI 新增/修改。
- `validate_document(doc)`：驗證 Linux document 並傳回深複製。
- `encode_windows_json(doc)`：Windows v2 JSON bytes。
- `encode_tsv(doc, include_template=True)`：4 欄 TSV bytes，可加官方模板。
- `encode_linux_json(doc)`：原格式無損備份，保留識別碼、分類、群組與中文別名。
- 所有無效或無損轉換不可行的情況拋出 `EngineeringExchangeError(ValueError)`，不將詞條正文附入錯誤。

Canonical row 使用 `id=user-<sha256(JSON[input,output])>`、`category=user`、單筆 aliases/outputs、annotation 與 zh_aliases。修改輸入碼/候選時重新使用 `make_term`。Windows 不提供 Linux 自訂識別碼/分類/多值分組欄位；這些舊資料轉 Windows JSON/TSV 會明確拒絕，改用 Linux JSON 保留。不得默默展開或捨棄 metadata。

## 契約

- 最多 500 筆，讀入及每一輸出檔最多 256 KiB。Linux 多值詞條展開的映射也檢查上限。
- 輸入碼 2–64 可見 ASCII，不能 # 起始；輸入碼不分大小寫搭配原樣 output 檢查重複。
- output 最多 128 UTF-16 單位；annotation 最多 80 Unicode scalar；中文別名最多 16 個、每個 128 UTF-16 單位。
- 中文別名不能重複、含首尾 Unicode White_Space 或 、 , ， 分隔符。
- 精確遵循 Windows safe_text 控制字元和不可見字黑名單；不是擅自禁止全部 Unicode Cf。
- 未知欄位、重複 JSON key、NaN、錯誤版本、無效 UTF-8/代理碼、歧義 TSV 均拒絕。
- TSV 僅以 LF/CRLF 分行，UTF-8 BOM 僅 TSV 開頭允許；模板、註解是資料，沒有執行或網路行為。
- 匯入大小限制適用來源檔；產生 Linux 識別碼增加的內部大小不會改變 Windows 原格式是否合法。每次匯出依其實際 bytes 檢查大小。

## 實測

- Ubuntu 26.04 host Python：16 組通過，`linux-engineering-exchange/host.log`。
- Ubuntu 24.04 Noble PRoot Python：16 組通過，`linux-engineering-exchange/noble.log`。
- 測試全部使用合成資料：往返、大小寫/上下標、邊界、全套禁止字元、別名、舊格式、異常 schema、無損拒絕、原 document 不被修改。
- GUI 匯入預覽/存檔互動：NOT_RUN，由整合階段接續；不宣稱真實輸入法操作完成。
