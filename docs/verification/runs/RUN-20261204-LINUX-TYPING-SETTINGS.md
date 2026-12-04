# Linux 可攜打字設定對齊

更新時間：2026-12-04T15:42:02+08:00

## 實作範圍與對應

Windows 對照來源：`upstream/windows-chewing-preferences/src/config.tsx`、`src/App.tsx` 與 TSF `tip/src/text_service/chewing.rs`。本批處理 runtime；GTK 設定入口由整合端提供。所有新增設定的繁中名稱已寫入 zh_TW catalog，標準配置名稱由「預設鍵盤」明確改為「標準注音（大千）」；serialized `Default Keyboard` 不變。

| Linux key | 型別／預設 | Windows key |
| --- | --- | --- |
| DefaultEnglish | bool false | default_english |
| DefaultFullSpace | bool false | default_full_space |
| EscCleanAllBuf | bool false | esc_clean_all_buf |
| EnableAutoLearn | bool true | enable_auto_learn |
| EnableFullwidthToggleKey | bool false | enable_fullwidth_toggle_key |
| FullShapeSymbols | bool true | full_shape_symbols |
| EnableCapsLock | bool false | enable_caps_lock |
| LockChineseOnCapsLock | bool true | lock_chinese_on_caps_lock |
| ShowNotification | bool true | show_notification |
| CursorCandidateList | bool true | cursor_cand_list |
| SortCandidatesByFrequency | bool false | sort_candidates_by_frequency |
| ShiftKeySensitivity | int 200，100–1000 | shift_key_sensitivity |
| ConversionEngine | int 1，0簡單／1智慧／2模糊 | conv_engine |

既有的 AddPhraseForward、ChoiceBackward、AutoShiftCursor、SpaceAsSelection、EasySymbolInput、SelectionKey、PageSize、Layout、FHoldDelayMs 與雙 Shift 已有對應。此批不覆寫使用者已儲存設定，也未統一舊 Linux 選項的新安裝預設值。Windows ChoiceBackward=false／AutoShiftCursor=true／SpaceAsSelection=false／PageSize=9；原 Linux 對應仍 true／false／true／10，整合端若要改新安裝預設需明確處理回歸。

Caps Lock 使用觀察到的燈號狀態決定內部中英文，不切換到 keyboard-us。Caps 模式優先於雙 Shift；GTK 宜停用雙 Shift 與 DefaultEnglish 以免誤導。未完成組字時不改模式、不丟字。DefaultEnglish 與 Caps 英文均實測保留 F 長按符號。

Esc=false 在 libchewing 0.11 對已完成組字會回 Ignore，上游 Fcitx filter 原本會誤提交；本批明確攔截仍在編輯中的組字，保持原文。Context reset 仍用暫時 clear-all 清乾淨舊輸入情境，再恢復使用者 Esc 設定。

## Backend 能力

`runtime_capabilities.py --probe-root <已存在的可寫暫存目錄>` 回傳 JSON `options` 和 `layouts` 布林字典。探測使用全新臨時詞庫，不讀私人資料。新的詞庫可由 backend 印出初始化警告，不代表讀取了使用者詞庫。GUI 必須依結果停用不支援項。

- Noble 0.6：THL 台灣華語羅馬拼音、MPS2 注音二式可用；Colemak／DH／Workman 不可用，設定 constraint 拒絕。SortCandidatesByFrequency 與 ConversionEngine 選擇不可用，runtime 正規化成 false／1，不宣稱切換成功。
- Host 0.11：上述 6 個新增 layout、頻率排序與 3 種 conversion engine 都可用。
- 精業映射修正為 `KB_GIN_YIEH`；保留所有既有 serialized layout 名稱。
- 以 libchewing 名稱查詢，不以 Windows enum 數字猜 mapping。

能力實作參照上游 v0.11.0 C API：
https://github.com/chewing/libchewing/blob/v0.11.0/capi/src/io.rs

## 驗證

受測模組 SHA256：`f23f4a0eaf40514610fbd8b597ccc6061a6ee79cd1948ad92ba209384b312337`。
`linux-runtime-verify/source2` 與從 HEAD 模板重新產生的 `source-audit` 已做逐檔比較，內容相同。

- Noble Release 建置成功；第一輪全套既有 21 組契約、80 項整合與新增 19 項 layout 回歸通過（build2.log）。
- 設定專用最終案例：Noble **31 項 PASS**、host **32 項 PASS**。Host 多 1 項用於三種 modern conversion mode；Noble 驗證不支援時拒絕選擇。
- Host 最終模組的 layout **19 項 PASS**。
- Esc=false 首次 host 回歸失敗，修正後兩環境專用案例通過；最後兩個 F 計時測試的初版虛擬 event timestamp 未跟 wall clock 前進，修正測試時間後通過，沒有以放寬實作條件規避。
- 真實 GUI／實體 Caps Lock LED／Wayland/X11：**NOT_RUN**。未安裝、未重啟 live IME、未修改使用者配置與個人詞庫。

原始日誌：`linux-typing-settings/`。
本批之後若再整合 APP 規則或英文候選，應對整合後最終模組跑整合回歸。
