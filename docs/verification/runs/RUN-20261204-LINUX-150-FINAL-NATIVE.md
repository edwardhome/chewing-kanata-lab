# Linux 1.5.0 Recovery 前原生模組驗證

本紀錄已由 `RUN-20261204-LINUX-150-INTEGRATION.md` 的 final-3 完整驗證取代；僅保留中間證據。

更新時間：2026-12-04T16:29:08+08:00

基準 `release/linux-1.5.0@9b08143`，加上本輪未提交的新安裝預設與測試入口變更；原生檔案 SHA 清單為 `linux-150-final-native/native-source.sha256`。原生模組不受之後 GTK 資源修改影響，但完整安裝包仍須另驗證。

- fresh upstream：`/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-150-validation/source-final-2`。
- Noble Release build：`/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-150-validation/build-final-2`。
- 模組：`build-final-2/src/libai-chewing.so`；SHA256 `8c5549101fcf014eca6b8d99e1769f2e86d24dc5294e9264261bd2478e775d37`。
- 資源由共同 `prepare_resources.py` 輸出至 `build-final-2/src/resources`，物件連結 harness 使用 `build-final-2/resources -> src/resources`，動態 pipeline 與打包對齊同一資源位置。
- `build-final-2/stage` 僅 DESTDIR staging，沒有安裝到桌面或 /usr。

## 結果

Noble PRoot 24.04 與 WorkstationY 26.04 各執行 30 個 suite invocation，全部 PASS。兩環境使用相同已編譯測試與模組，分別載入各自 libchewing/Fcitx runtime；不是將 26.04 當作原生 24.04。

| 群組 | Noble | Host |
|---|---:|---:|
| C++ 契約：F8、APP3、工程3、Ollama2、私人庫保護5、common4、managed3 | 28 | 28 |
| 共同英文前綴 full-scan oracle（包含於 common4） | 2,839 | 2,839 |
| XKB 七種布局、Shift/Caps 交叉比較，另含 shortcut parser | 1,152 | 1,152 |
| Python 詞庫管理後端 | 30 | 30 |
| addon：F10、parity4、1.4回歸24、詞庫5、common7、managed3、native選字6 | 59 | 59 |
| 無 Ctrl 詞庫持久化負控制 | 1 | 1 |
| Ollama lifecycle | 4 | 4 |
| 真實 Fcitx pipeline：雙Shift | 32 | 32 |
| 布局 | 19 | 19 |
| 輸入設定（含兩組新預設契約） | 33 | 34 |
| 首字長按 | 23 | 23 |
| 未映射F回復 | 15 | 15 |
| APP規則 | 15 | 15 |
| 部分設定保存 | 21 | 21 |
| 快捷鍵與精確移除 | 21 | 21 |
| 模組載入/資料隔離與170工程資源 smoke | 2 | 2 |

Host 設定多一組來自 libchewing 0.11 支援三種 conversion mode，Noble 0.6 則驗證不支援時明確拒絕，不是假裝相同能力。

## 修正與診斷

新安裝預設對齊 Windows 1.5：PageSize=9、ChoiceBackward=False、AutoShiftCursor=True、SpaceAsSelection=False。既有明確設定繼續優先，pipeline 同時核對 configuration 與 native context getters。

初次新預設回歸在 userphrase reopening 失敗：舊 fixture 把游標留在詞尾卻假定 backward 預設，forward 下只看到尾字候選。已將詞庫持久性與 exact-forget 的 backward fixture 明確指定方向；既有 forward 測試仍保留，沒有修改業務選字來遷就測試。`final-noble-2.log` 保留該失敗，最終有效結果為 `final-noble-3.log`、`final-host.log` 及各獨立 log。

第一個 source-final/build-final 因收到新預設要求中止；最終使用帶 `-2` 的來源和建置。未覆蓋早期證據。

## 重用入口與限制

`test_headless.sh FRESH_UPSTREAM NEW_BUILD` 產生來源、Release build、正確資源及完整測試。
`run_final_tests.sh GENERATED_SOURCE BUILD UNIQUE_LABEL reuse` 在主機重播相同模組與已編譯測試；compile 模式在 Noble 編譯測試。每輪使用新的 HOME/XDG/TMPDIR；拒絕重用既有測試 home。

所有桌面安裝、重啟、實體鍵盤、GUI、Wayland/X11、真實 Ollama 模型：NOT_RUN。Ollama 測試使用本機合成 mock。Python 詞庫檔案皆為合成 fixture。未讀寫 live 個人詞庫，未改 Kanata，未發布。
