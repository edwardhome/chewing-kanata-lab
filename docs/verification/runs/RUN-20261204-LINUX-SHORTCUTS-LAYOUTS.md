# Linux 快捷鍵與英文布局移植驗證

更新時間：2026-12-04T16:06:46+08:00

工作樹：`feature/linux-app-defaults`。此段基於已驗證 APP 修正，並納入 `1f83995`、`6d4f67e`、`8f8c6d4` 的鍵盤／typing 設定與父任務 `979c7cc` 的 APP override 整合。所有工作在 `/home/defu/Documents/project/ckai-ubuntu24-build/work/shortcuts-verify`；未安裝或重啟主機輸入法。

## 實作

- 四個 Windows 引擎動作：`text`、`toggle_simplified_chinese`、`toggle_hsu_keyboard`、`selecting_unlearn_phrase`。預設 Ctrl+F12／Ctrl+Delete；不把全域桌面快捷鍵當成引擎設定。
- `keybindings.json` 支援 64 筆、64 KiB 上限、精確 Ctrl／Alt／Shift／Super 組合；只修飾鍵不接受。空設定停用預設，錯誤檔案不回退預設。Python backend 支援驗證、原子儲存與唯一備份。
- 文字快捷鍵先提交已完成的原組字，再輸出明確設定文字；未完成注音／敏感欄／活動 F 手勢不觸發。
- 繁簡交給真實 Fcitx chttrans Action；標準／許氏切換只在安全空組字時作用，不擅自覆寫持久設定。
- 忘詞嚴格要求原生 `ChewingCandidateWord`，不刪 managed 工程候選；以候選字數、目前 phoneSeq 及已測 libchewing 的 cursor 語意取精確讀音。先 lookup 確認自身私人詞庫有該 pair，才 remove；同字不同讀音保留。
- 公用 `chewing_kanata::nativeCandidateSpanStart(ctx, length)`：0.6 開啟候選後 cursor 是詞首；0.11 後方選取則是含尾游標，起點為 cursor-(length-1)。前方選取皆直接 cursor。
- 混合符號的 phoneSeq 不含符號，而公開 C API 未提供 symbol-to-phone 對應；拒絕猜測刪詞，顯示錯誤並攔截此 Ctrl+Delete，避免傳到應用誤刪文字。內建詞／未學習詞與管理詞庫候選也不冒充可刪的私人詞彙。
- 0.11 原生 unlearn 會重新選字，可能改變呈現字形；測試確認注音序列、組字長度與未提交狀態保留。
- 英文布局設定 `SimulateEnglishLayout`：0 無、1 Dvorak、2 Carpalx、3 Colemak、4 Colemak-DH ANSI、5 Colemak-DH Orth、6 Workman。使用原始實體 XKB keycode，已核對 dbus／ibus／xim／wayland_v2；0／未知前端／未知鍵碼不猜位置。Ctrl／Alt／Super 不重映射；中文注音配置獨立。Shift+F 保留既有大寫 F 優先；F 短按回放該實體布局字元，長按仍為 F 層。
- 真正框架 Reset 現在明確 close candidates／clean preedit／clean bopomofo，修正一次 Esc 在候選開啟時只關窗但殘留舊 buffer 的問題。普通 Esc 與 focusOut 原生 flush 行為未更動。

## 驗證結果

| 項目 | Noble 24.04 PRoot | Ubuntu 26.04 主機 |
| --- | --- | --- |
| 實際 addon + Fcitx Instance 快捷／布局 pipeline | PASS，21 項 | PASS，21 項 |
| 雙 Shift 回歸 | PASS，32 項 | PASS，32 項 |
| APP 預設回歸 | PASS，14 項 | PASS，14 項 |
| 獨立 xkbcommon 物理布局／Shift／Caps 比較 | PASS，1152 組 | PASS，1152 組 |
| Python 快捷維護 backend | PASS，7 項 | PASS，7 項 |
| Windows pinned INVERTED maps 對照 | PASS，570 個 ASCII 項目（同一演算法） | 不重複計數 |
| 真實桌面／實體鍵盤／GUI | NOT_RUN | NOT_RUN |

21 項 pipeline 中：精確文字與前綴提交、未完成注音保護、安全欄、修飾鍵、release、標準／許氏、真 chttrans、六布局 rawcode（故意傳錯 keysym）、0／未知前端fallback、F tap／ShiftF／F長按、中文不映射、忘詞確切讀音／同字不同音／非零範圍／前向範圍、無候選保護、mixed 拒刪、framework Reset。

測試的 keyboard-us 是最小 passthrough fixture；InputContext → Instance → addon 與 chttrans 都是真實實作，不代表實際桌面 frontend 驗收。私人詞庫均為全新隔離合成資料，未讀主機使用者詞庫。每個刪詞 case 使用不同合成詞並先確認 lookup=1，避免 0.11 重新加入已刪 tombstone 的行為造成假陽性。

受測模組 SHA256：`cb0d949daa8e82db0d54a90088c8b292950178cbc465363bf1279f3cd165018c`。
已從乾淨 upstream 重新生成 `source-audit`，`eim.cpp`、`eim.h`、shortcut helper 與受測檔逐一相同。Raw logs 與 Windows map parity JSON 見 `ubuntu-shortcuts-layouts/`。

## 來源與平台限制

- Windows 1.5.0 release replay 的 Cargo.lock 釘選 `chewing 0.14.0-alpha.4`、commit `ec7f595ea7726fa06a9493e819b81669eba605a5`；[精確 map 來源](https://codeberg.org/chewing/libchewing/raw/commit/ec7f595ea7726fa06a9493e819b81669eba605a5/src/input/keymap.rs) 的 6×95 項與輸出一致，來源 hash 保存在 JSON。
- 布局事實資料另由本機 xkeyboard-config `symbols/us` 核對，保留完整 Expat notices `XKEYBOARD-CONFIG-COPYRIGHT.txt`，未複製 Windows GPL UI 或 TSF 實作。
- Fcitx5 5.1.19 protocol code：[dbus](https://github.com/fcitx/fcitx5/blob/5.1.19/src/frontend/dbusfrontend/dbusfrontend.cpp)、[ibus](https://github.com/fcitx/fcitx5/blob/5.1.19/src/frontend/ibusfrontend/ibusfrontend.cpp)、[Wayland v2](https://github.com/fcitx/fcitx5/blob/5.1.19/src/frontend/waylandim/waylandimserverv2.cpp)、[XIM](https://github.com/fcitx/fcitx5/blob/5.1.19/src/frontend/xim/xim.cpp)。
- Native C API：[0.6 choice cursor](https://github.com/chewing/libchewing/blob/v0.6.0/src/choice.c)、[0.11 cursor/unlearn](https://github.com/chewing/libchewing/blob/v0.11.0/capi/src/io.rs)。舊後端沒有任意選取 mixed buffer 的公開 symbol-phone map，並未以字形猜音補齊。

Noble 僅在隔離 PRoot 補 `libxkbcommon-dev`（測試）與 `fcitx5-module-chttrans`（驗證真繁簡）及其依賴；主機既有相同運行元件，未修改。

## 父任務包裝介面

- resources 加入 `keybindings.py`、`SHORTCUTS.txt`、`XKEYBOARD-CONFIG-COPYRIGHT.txt`；native config 自動提供 SimulateEnglishLayout 整數範圍。
- 執行 `test_shortcuts_pipeline.sh GENERATED_SOURCE BUILD NEW_HOME`；Noble 編譯出的 `BUILD/test-shortcuts` 可直接在 26.04 載入同模組作跨 libchewing 回歸。
- `TMPDIR=PROJECT_TMP PYTHONDONTWRITEBYTECODE=1 python3 packaging/linux/ubuntu24/test_keybindings.py`。
