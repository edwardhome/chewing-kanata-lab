# Ubuntu 注音鍵盤配置核對

更新時間：2026-12-04T15:28:19+08:00

## 結論

使用者回報 dev.ubuntu.4 注音鍵位錯位、無法輸入「測試」。本輪唯讀查到使用者設定 `Layout="ETen Keyboard"`，並確認桌面載入 dev.ubuntu.4。這是倚天配置，與標準注音不同。無法從此設定追溯是何時或由誰選取，不把它描述成使用者誤操作或已證實的安裝器缺陷。

原始碼預設為 `ChewingLayout::Default`，初步測試把 11 項配置名稱與同一份映射表比對，未察覺精業名稱的拼字錯誤。後續獨立能力探測發現上游 `KB_GIN_YEIH` 應為 `KB_GIN_YIEH`，錯名會回落標準配置；已修正並加上非 Default 必須大於 0 的獨立檢查。倚天配置正確，並非本次使用者錯位的程式索引缺陷。由真正 addon 和 Fcitx 輸入事件流程確認：

- 標準注音：`h` → ㄘ、`k` → ㄜ、`g` → ㄕ。
- 標準注音：`h k 4 g 4 Enter` 提交「測試」。
- 倚天配置：`h` → ㄏ，同樣的標準按鍵序列不能形成「測試」。
- 從倚天改回標準後，不重裝 addon 就能再次提交「測試」。

## 使用者恢復步驟

在 Fcitx 設定中選取 **AI新酷音 → 設定 → 鍵盤配置 → 預設鍵盤（Default Keyboard）**，套用後回輸入欄測試。上游 zh_TW 將標準大千配置標成「預設鍵盤」，較不直觀；不是「倚天鍵盤」。本輪沒有更改使用者設定或重啟輸入法。

## 驗證

來源基準：`6c290edcec565fdb39062133e618c4d441be0a95`。
受測 addon：`shift-caret-verify/build/src/libai-chewing.so`，為已完成 dev.ubuntu.4 的 Noble Release 二進位。

| 環境 | 結果 | 證據 |
| --- | --- | --- |
| Ubuntu 24.04 Noble PRoot，libchewing 0.6 | 19 項 PASS | `linux-layout/noble.log` |
| Ubuntu 26.04 WorkstationY，libchewing 0.11 | 19 項 PASS | `linux-layout/host.log` |
| GUI／實體鍵盤 | NOT_RUN | 等待使用者桌面測試 |

19 項包含：1 個新設定預設值、11 個配置 enum、3 個基本注音鍵、1 個完整「測試」提交、2 個倚天對照、1 個切回標準後恢復。

測試建立新的隔離 HOME／XDG config／data，不讀取個人詞庫，不更動 live config。每次按鍵包含 keydown／keyup，經 `InputContext::keyEvent` 與真實 `Instance` 加載 addon；原生 keyboard addon 不可直接被此測試程序連結，因此沿用既有最小 passthrough fixture。這不等同桌面 frontend、實體鍵盤、Wayland/X11 驗收。

主機沒有 Fcitx／libchewing 開發 headers 與 pkg-config metadata，直接在主機編譯測試的初次嘗試失敗；之後在既有 Noble 工具鏈編譯，再將同一個測試程序於 host 執行、連結 host 的 runtime libraries。沒有為測試安裝新套件。

重跑命令（HOME 路徑必須尚不存在）：

```sh
/work/linux-layout-check/adapters/fcitx5/ubuntu/test_layout_pipeline.sh \
  /work/shift-caret-verify/source /work/shift-caret-verify/build \
  /work/shift-caret-verify/layout-noble-new-home
```

主機以編譯後 `build/test-layout NEW_HOME build/src/libai-chewing` 執行。測試已接入 `packaging/linux/ubuntu24/test_headless.sh`，後續新包應對最終模組再執行同樣案例。
