# Windows 1.4.1-dev.1 小型提示與候選窗避讓驗證

更新時間：2026-12-03T13:52:20+08:00

以使用者驗收並已發布的 Windows 1.4.0 為基準。使用者明確要求只改 Windows 提示大小；另由實拍照片確認英文 H 候選窗在靠工作列的聊天框遮蔽輸入文字，授權一併修正。Mac 未修改。

## 變更與限制

- 中／英文與儲存成功顯示為「中／英／已儲存」，通知固定 12 DIP、水平4／垂直2 DIP邊距，移除大陰影。候選字設定大小不變，儲存失敗完整原因保留，詞庫寫入與讀回驗證未改。
- 原候選窗在底部放不下時僅夾回螢幕內，會壓住輸入行。現在依 TSF 活動游標端的可見文字行與監視器工作範圍分上下放置，包含頁碼與陰影的完整視窗放不下時改到另一側。
- 短／窄可用範圍以選中列／欄移動顯示區，保留原候選索引及鍵盤順序。不足一個字高的極端範圍無法保證文字完整可讀。無效、clipped、0高座標拒絕使用，避免使用舊座標蓋字。
- 獨立唯讀程式審查找出的水平裁切及編譯語法問題均已修正。沒有安裝、註冊、重啟輸入法或使用者應用；Mac、Kanata、私人詞庫未變動。

## 已執行驗證

| 項目 | 結果 |
| --- | --- |
| Windows `cargo test --locked --offline -p chewing_tip --lib text_service::ui_elements` | 35 PASS、0 FAIL；99不相關測試被filter，不宣稱全套重測 |
| 新增幾何／受限顯示測試 | 11項，含於上述35項 |
| Native workspace locked offline Release | PASS；保留既有warnings |
| Preferences locked offline Release、前端build | PASS；保留bundle大小warning |
| Native完整patch重播 | 68項，tree `129a7f22cfaf386690a8ccef75ca6ae3ecd9a1b7` |
| Preferences完整patch重播 | 40項，tree `9f5dd1c04bdc1fb447e054d9271d2d7ca7a43f2f` |
| 套件ValidateOnly | PASS，未做安裝變更 |
| ZIP CRC／manifest | 29項雜湊及精確檔案集合PASS |
| AMD64 PE | 3項PASS |
| 與1.4.0相比非執行檔／非版本payload | 25項逐位元組相同 |
| 實機底部聊天框／DPI／多螢幕／候選選字 | NOT_RUN，交由使用者自行安裝驗證 |

## 來源與交付

- 封裝root：`e2dd0989486fa0f99cb1caceaa9fd5f479578478`
- Native：`cc2cdb74c578069eff149e62b1de45080d8811d5`
- Preferences：`cececddda032651ab212fd0d4fac4bdce6087144`
- 隔離分支：`fix/windows-compact-popups-1.4.1`
- ZIP：`AI-Chewing-Windows-x64-1.4.1-dev.1.zip`，11,275,620 bytes
- SHA-256：`f67a72f49ffa1afd1fa0b42bc543137964c77d340b5af9a4e47745d1719b31a8`
- Mac交付：`/Users/defu/Documents/AI-Chewing/1.4.1-dev.1/`
- 同一ZIP與說明已複製到Synology本機 `Codex-Handoff/AI-Chewing/1.4.1-dev.1/` 並讀回核對；Zbook同步狀態未查驗。
- WorkstationX共用root維持乾淨 `main@f03b9beb`；實作與建置在既有 `.cache/input-140` 隔離工作樹。巢狀共用產品來源未切回歷史upstream main。
- 本輪沒有合併main、推送新修正、建立Tag或Release；正式1.4.0與已發布資產維持原樣。

原始證據位於 `windows-1.4.1-dev.1/`，文字以UTF-8／LF存檔並附SHA256SUMS。Linux1.4.0詞庫修正另由WorkstationY AGY處理，不包含在此Windows驗收內。
