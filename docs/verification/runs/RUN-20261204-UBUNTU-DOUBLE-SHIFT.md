# Ubuntu 雙 Shift 與引擎內英文驗證

更新時間：2026-12-04T15:08:41+08:00

## 範圍與結果

基線 `01e9e25`；分支 `fix/ubuntu-double-shift-caret`。本報告只涵蓋雙 Shift、引擎內中英文模式及相關 headless 回歸。未安裝、未重啟桌面輸入法、未更動使用者 Fcitx 設定、Kanata 或私人詞庫。

- `EnableDoubleShift=True` 預設啟用；`DoubleShiftIntervalMs=300`，設定範圍 100–1000 ms。兩個新設定附繁體中文翻譯。
- 當 AI 新酷音為目前引擎、輸入框有焦點且不是敏感欄位時，在 Fcitx `PreInputMethod` 階段觀察按鍵；純 Shift 只 filter、不 accept，避免核心 `AltTriggerKeys=Shift_L` 把使用者切到原生英文，同時保留客戶端 Shift 修飾鍵。
- 兩次乾淨的 Shift 按下／放開切換 libchewing 中英文；英文仍留在 AI 新酷音，所以 F 層繼續有效。其他引擎及停用本選項時，原生快捷鍵行為保留。
- 模式標示使用 `InputMethodEngineV2::subModeLabelImpl` 及 `showInputMethodInformation`：中／EN。未自行繪圖或添加座標偏移。
- 重複、長按、重疊左右 Shift、插入其他按鍵、焦點／輸入框／模式／設定變更皆清除待完成手勢。事件時間為 0 時使用 steady clock，切換時間來源清除手勢。
- 有未完成注音、中文或 ASCII 組字、候選清單、F 手勢時，拒絕模式切換，原文保留；不猜測清除、不自動提交。

## 實際測試數量

| 項目 | Noble 24.04 PRoot | Ubuntu 26.04 主機 |
|---|---:|---:|
| 真 addon + Fcitx Instance pipeline | 32 PASS | 32 PASS |
| F 層 E2E | 10 PASS | 10 PASS |
| 功能 parity E2E | 4 PASS | 4 PASS |
| 1.4 F 回歸 | 24 PASS | 24 PASS |
| 詞庫儲存／重開／讀回 | 5 PASS | 5 PASS |
| 詞庫無 Ctrl 負控制 | 1 PASS | 1 PASS |
| Ollama lifecycle（本機合成回覆） | 4 PASS | 4 PASS |
| F 契約 suite | 8 PASS | NOT_RUN |
| app rule 契約 suite | 3 PASS | NOT_RUN |
| engineering lexicon 契約 suite | 3 PASS | NOT_RUN |
| Ollama protocol 契約 suite | 2 PASS | NOT_RUN |
| 詞庫防丟失契約 suite | 5 PASS | NOT_RUN |

兩環境各 80 個整合案例（32 + 10 + 4 + 24 + 5 + 1 + 4）；另外 21 組契約 suite 只在 Noble 執行。未將 suite 誤當單一 assert 數量，也未把舊版結果當本輪重測。

Pipeline 32 個案例包括：預設單 Shift 不退出引擎、雙左／右／交替 Shift、三／四 tap 配對、期限／長按／repeat／重疊、Shift 方向鍵的 filtered/accepted 旗標、Shift+F、其他修飾鍵、焦點／reset／雙 context／輸入法切換隔離、孤立 ㄑ／完整中文／ASCII 原文保存、time=0／來源改變／uint32 wrap、Password bypass、設定變更取消手勢、英文短 F／Shift+F／完整 F hold release、切回中文 F early chord，以及停用功能後 native Shift 切換的正控制。完整逐項斷言與 PASS 名稱見測試原始碼及日誌。

## Pipeline 邊界與限制

測試以 Fcitx 的動態 addon loader 載入實際 Release `libai-chewing.so`；輸入事件走 `InputContext::keyEvent` → `Instance::postEvent` 與真實 watcher／hotkey 階段，沒有直接呼叫新酷音 `keyEvent` 假裝 pipeline。

Ubuntu 將 keyboard addon 靜態編入 fcitx5 可執行檔，未提供可供測試程式載入的 factory。因此測試註冊最小無動作 keyboard fixture 作為 `keyboard-us` 目標；AltTriggerKeys 比對、切換與 ai-chewing addon 仍是真正的 Fcitx 核心。這不是原生 keyboard addon 或實體前端驗證。

- GUI、實體鍵盤、Wayland/X11 前端、游標定位、桌面提示是否真的貼近游標：NOT_RUN。
- 真實 Ollama 模型服務：NOT_RUN；lifecycle 使用既有合成測試。
- 敏感欄位 pipeline 明確驗證 Password flag；實作同時使用框架 PasswordOrSensitive mask。
- 方向鍵 flags 驗證空組字中文 Shift+Left 與內部英文 Shift+Right；有組字時的前端選取體驗仍待使用者。
- 測試開發階段的 fs namespace、模組隱藏 RTTI、缺少靜態 keyboard factory、過早結束 event loop 問題屬測試程式修正；最終日誌為全數成功，未聲稱這些是產品故障。

## 環境、建置與交付入口

主機為 Ubuntu 26.04.1，Fcitx 5.1.19、libchewing 0.11.0；Noble PRoot 為 Ubuntu 24.04.5 userspace，Fcitx 5.1.7、libchewing 0.6.0。Noble 並非原生桌面 Ubuntu 24.04。

以下路徑均位於 WorkstationY：

- 工作樹：`/home/defu/Documents/project/ckai-ubuntu24-build/work/ubuntu-shift-caret`
- 生成來源：`/home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-verify/source`
- 上游 pinned commit：`918156ad0157da66a8fd1afff5fbcad40e38a85b`
- Release build：`/home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-verify/build`
- 完整 stage：`/home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-verify/build/stage`，含 addon、inputmethod、icons、locale。
- 本輪回歸命令：`/home/defu/Documents/project/ckai-ubuntu24-build/work/shift-caret-verify/regression.sh`，副本保存在本報告旁。
- Pipeline 可重用入口：`adapters/fcitx5/ubuntu/test_double_shift_pipeline.sh <generated-source> <build> <new-test-home>`；已加入既有 `packaging/linux/ubuntu24/test_headless.sh`。
- 主機26.04直接執行 Noble 生成的測試 binary，載入26.04系統 Fcitx/libchewing；使用全新 Project 下的合成 HOME。

Release addon SHA256：`a8ecaf839606bb8dd56df4ecc2c4b8125ee2fa8b92592076caf43526c30e7609`。包裝可另行 strip；包裝後 hash 另驗。

原始日誌：[ubuntu-double-shift/](ubuntu-double-shift/)：`pipeline-noble-final.log`、`pipeline-host-final.log`、`regression-noble.log`、`regression-host.log`、`build.log`、`build-final.log`、`environment.log`。回歸 log 內既有測試使用 explicit flag constructor 的編譯警告未修改，所有程序成功結束。
