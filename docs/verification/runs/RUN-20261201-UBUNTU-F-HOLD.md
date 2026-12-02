# Ubuntu 1.3.1-dev.ubuntu.2 原生 F 長按與組字整合驗證

更新時間：2026-12-01（Asia/Taipei）  
開發分支：`feature/ubuntu-f-hold`（自 `main` `4e2fc65d1872c8533ee82ab65cde5aec954aa26a` 分出）

---

## 1. 變更範圍與實作

- `adapters/fcitx5/include/fcitx5_f_hold.h`、`adapters/fcitx5/src/fcitx5_f_hold.cpp`：
  - `FHoldGesture`：對齊 `policy-core/src/f_hold.rs` 狀態機（預設 150ms、夾取 100–1000ms、嚴格大於門檻才進層、門檻前或恰好門檻的其他鍵取消手勢並補打 `F`、未用分層放開僅恢復一次 `F`、`Cancel` 永不補打）。
  - `FCompositionBuffer`：空 append／控制字元／超長拒絕與空 backspace 不標記 `layerUsed()`；已使用過分層後即使退格到空仍維持 `layerUsed() == true`。
  - `ordinaryKeyBeforeDeadline`：對齊 Windows `f_preview.rs`，以按鍵事件時間戳保護門檻前／恰好門檻之連打不被晚到計時器誤吞。
  - `FLayerMappingSnapshot`：對齊 Windows `chewing_tip_core/src/f_layer.rs` QWERTY 預設對照表，於手勢啟動時建立不可變快照。
- `adapters/fcitx5/ubuntu/prepare_source.py`：
  - 於固定上游 `fcitx5-chewing` 5.1.1（`918156ad0157da66a8fd1afff5fbcad40e38a85b`）乾淨副本整合 `fcitx5_f_hold`、`FHoldDelayMs` 設定項、`ChewingEngine` 事件路徑、`EventLoop::addTimeEvent` 計時器、`previewContext_`（`:memory:` 隔離預覽不碰觸原版詞庫）與 `updateUI`／`commitFLayerSymbols` 組字保留。
  - 偵測安全欄位（`CapabilityFlag::PasswordOrSensitive` 使用 `testAny`）、`Shift+F`、`Ctrl/Alt/Super`、候選視窗開啟與 `FocusOut`／`Reset`／`SwitchInputMethod` 取消機制。

---

## 2. 實際測試結果（2026-12-01）

所有原生編譯與執行測試皆於獨立 Ubuntu 24.04.5 LTS AMD64 PRoot（GCC 13.3.0、CMake 3.28.3、Ninja 1.11.1、Fcitx5Core 5.1.7、libchewing 0.6.0）完成；安裝器測試於 Ubuntu 26.04.1 主機與 Ubuntu 24.04.5 PRoot 非 root 使用者各跑一次（臨時 HOME/XDG）。未安裝或重啟任何系統輸入法。

- **C++ F-hold 契約單元測試**（`adapters/fcitx5/tests/test_fcitx5_f_hold.cpp`）：**7 組套件通過**。
- **Fcitx5 Headless 端到端整合測試**（`adapters/fcitx5/ubuntu/test_f_hold_e2e.cpp`，連結真實 `fcitx::Instance`、`EventLoop` `sd-event` 計時器、`ChewingEngine` 與 `libchewing`）：**10 項案例通過**（含 keydown 立即原音預覽、短按補打、門檻內 `F+U -> ㄑㄧ` 連打、175ms 真實計時器進層與撤回預覽、未用放開恢復一次、用後刪空不補 `F`、`F+R+2 -> +@` 提交、`Shift+F` 放行、保留原有注音 `ㄐ` 並疊加 `ㄐ+`、密碼欄停用、FocusOut 取消不跨欄補字、隔離詞庫確認）。
- **合成隔離情境 smoke test**（`adapters/fcitx5/ubuntu/test_isolated_context.cpp`）：**通過**（模組載入、原生 F 注音產生、僅建立 `ai-chewing/userphrase.sqlite`）。
- **安裝器測試**（`packaging/linux/ubuntu24/test_installer.py`）：**15 個 unittest 通過**（主機 + Noble PRoot 非 root 各一次）。
- **桌面實鍵／Wayland／X11／候選窗與跨視窗切換**：**`NOT_RUN`**（依規則保留給使用者實機安裝驗收）。

---

## 3. 新測試包與日誌

- **新測試包**：`/home/defu/ckai-ubuntu24-build/work/preview-f-hold/AI-Chewing-Ubuntu24.04-amd64-1.3.1-dev.ubuntu.2.tar.gz`
  - 大小：`99492` bytes
  - SHA-256：`f9fde32c052797c45d72540fc43b5b195c7ca05b24d271700e30bdba17677488`
  - 已保留既有 `/home/defu/ckai-ubuntu24-build/work/release-131/` 未動。
- **驗證日誌**（`docs/verification/runs/ubuntu-f-hold-20261201/`）：
  - [f-hold-unit.log](ubuntu-f-hold-20261201/f-hold-unit.log) (`e4449809112ba6def6e6e47a2bcb720bcee03627a4c7d738357ef0b3fbcdbfb6`)
  - [f-hold-e2e.log](ubuntu-f-hold-20261201/f-hold-e2e.log) (`52fb374310dfe9251f1ae3f5a8deca01503a73de4f14332b87f40a005566eaa5`)
  - [smoke.log](ubuntu-f-hold-20261201/smoke.log) (`ed97320cad145a6242a3b1a98bd619b1af794286ac4d4ef360964db420f7f1f7`)
  - [installer-test.log](ubuntu-f-hold-20261201/installer-test.log) (`902c04be66a68a554bd3782c1165e545942a46d3adbfdd923`)
  - [installer-noble-test.log](ubuntu-f-hold-20261201/installer-noble-test.log) (`774b72761c2baaaf8cc31cd241fc419d2c4148670ea66427e1fae36e6c2b12f1`)
  - [package.log](ubuntu-f-hold-20261201/package.log) (`17c2b0103901b1caf54da45498120726cf4a1f95d0ac3d07a32e874a39100474`)

---

## 4. 使用者手動驗收項目（`NOT_RUN`）

1. 解壓並以一般使用者執行 `python3 install-preview.py install`，自行重啟 Fcitx5 並加入 `AI Chewing (Ubuntu preview)`。
2. 於終端機、瀏覽器與文字編輯器（X11 與 Wayland）測試：
   - 單按 `F`：keydown 立即顯示 `ㄑ`（英文模式顯示 `f`），放開後保留一次。
   - 快速連打 `F+U`（`ㄑㄧ`）、`F+M`（`ㄑㄩ`）、`F+R`（`ㄑㄐ`）：不誤觸發符號層。
   - 長按 `F` 超過 150ms：預覽撤回後按 `R`（`+`）、`2`（`@`）、`B`（`°`）、`Space`（`0`）、`Esc`（`` ` ``）等輸出正確符號；長按未按任何層鍵放開僅補回一次 `F`；按層鍵後退格刪空放開不再補回 `F`。
   - `Shift+F`、密碼欄位、`Ctrl+C`、切換視窗/輸入法不跨欄補字。
   - 在既有注音組字中長按 `F` 輸入符號不破壞原組字與候選。

## 5. 明確缺項

- 尚未實作：APP 自動切換、共用詞庫／工程詞彙管理、Ollama 預測、設定翻譯資源／圖示獨立補齊與更新檢查介面。
