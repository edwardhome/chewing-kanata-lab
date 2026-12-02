# Ubuntu 1.3.1-dev.ubuntu.3 對齊 Windows 1.3.1 驗證報告

更新時間：2026-12-01（Asia/Taipei）  
開發分支：`feature/ubuntu-f-hold`（自 `main` `4e2fc65d1872c8533ee82ab65cde5aec954aa26a` 分出）

---

## 1. Windows 1.3.1 對齊項目清單

| 功能面向 | Linux (Fcitx5) 實作 | 對應檔案 |
| :--- | :--- | :--- |
| **F 長按與可撤回預覽** | `keydown` 立即 `:memory:` 注音/英文預覽、嚴格 `elapsed > delay`、門檻內連打補回、`Shift+F` 保留、密碼欄／焦點／修飾鍵取消、原生 `EventLoop` timer 與 `f-layer.json` 覆寫 | `fcitx5_f_hold.h/.cpp`、`prepare_source.py` |
| **APP 自動切換規則** | 基於 Fcitx5 `InputContext::program()`（Wayland desktop ID / X11 binary 名稱正規化）、`app-rules.json`、`Desired Config + Current Visit` 與安全欄位保護（預設 opt-in） | `fcitx5_app_rules.h/.cpp`、`prepare_source.py` |
| **Shift+字母英文與工程詞彙** | `Shift+[A-Z]` 英文組字、`engineering-terms.json` + `engineering-terms.user.json`（`I²C` 等補全與註解）、`Tab`/`Up`/`Down` 切換、`Enter`/`Space` 提交 | `fcitx5_engineering_lexicon.h/.cpp`、`prepare_source.py` |
| **Ollama 本機預測** | 嚴格限 `127.0.0.1` loopback、驗證本機 GGUF 模型（拒絕 `cloud` / `remote_host` / `remote_model`）、16 KiB 回應上限、背景執行緒非阻塞請求、`Ctrl+Alt+Space` 觸發、`Tab` 採納（預設關閉） | `fcitx5_ollama.h/.cpp`、`prepare_source.py` |
| **設定、翻譯、圖示與更新** | `FHoldDelayMs`、`EnableShiftLetterEnglish`、`EnableEngineeringLexicon`、`EnableAppInputRules`、`EnableOllama`、`OllamaModel`、`OllamaPort` 原生 Fcitx5 設定項；隨包附帶 `zh_TW` `.mo`、hicolor 圖示與唯讀 `check_update.py` | `prepare_source.py`、`check_update.py` |

---

## 2. 實際測試結果（2026-12-01）

所有原生編譯與執行測試皆於獨立 Ubuntu 24.04.5 LTS AMD64 PRoot（GCC 13.3.0、CMake 3.28.3、Ninja 1.11.1、Fcitx5Core 5.1.7、libchewing 0.6.0）完成；安裝器測試於 Ubuntu 26.04.1 主機與 Ubuntu 24.04.5 PRoot 非 root 使用者各跑一次。未安裝或重啟任何系統輸入法。

- **C++ 契約單元測試**（[unit-tests.log](ubuntu-parity-20261201/unit-tests.log)）：
  - `test_fcitx5_f_hold`：**7 組套件 PASS**
  - `test_fcitx5_app_rules`：**3 組套件 PASS**
  - `test_fcitx5_engineering_lexicon`：**2 組套件 PASS**
  - `test_fcitx5_ollama`：**2 組套件 PASS**
- **Fcitx5 Headless 端到端整合測試**（[e2e-tests.log](ubuntu-parity-20261201/e2e-tests.log)）：
  - `test_f_hold_e2e`：**10 項案例 PASS**
  - `test_parity_e2e`：**全數 PASS**（涵蓋 `app-rules.json` 切換 `code -> SYMBOL_MODE` / `firefox -> CHINESE_MODE`、`Shift+I` + `2` + `c` + `Tab` -> `I²C`、本機 `127.0.0.1` mock Ollama 預測 + `Tab` 採納、`f-layer.json` 自訂 `J -> λ` 長按輸出與隔離詞庫確認）
- **合成隔離情境 smoke test**（[smoke.log](ubuntu-parity-20261201/smoke.log)）：**PASS**
- **安裝器測試**（[installer-test.log](ubuntu-parity-20261201/installer-test.log)、[installer-noble-test.log](ubuntu-parity-20261201/installer-noble-test.log)）：**15 個 unittest PASS**（26.04 主機 + 24.04 PRoot 非 root）
- **桌面實鍵／Wayland／X11／真實 Ollama daemon 連線**：**`NOT_RUN`**（交由使用者實機安裝驗收）

---

## 3. 測試包與日誌

- **測試包**：`/home/defu/ckai-ubuntu24-build/work/preview-parity/AI-Chewing-Ubuntu24.04-amd64-1.3.1-dev.ubuntu.3.tar.gz`
  - SHA-256：`82dca28459b0ee15a0509217df1e610420ef572b78b55202fbf36a897ae1e8d8`
  - 已保留 `/home/defu/ckai-ubuntu24-build/work/release-131/` 與 `preview-f-hold/` 未動。
- **Ubuntu 26.04.1 主機相容性驗證**（[host-2604-verify.log](ubuntu-parity-20261201/host-2604-verify.log)，`54405db561168e9f89684cb74971c9e5393ce6a29adc38cd516f1f00ecf45f42`）：
  - `ldd` 與 `dlopen(RTLD_NOW)` 載入 `libai-chewing.so`：**PASS**（對齊 `fcitx5 5.1.19-1`、`libchewing3 0.11.0-1`）。
  - `test_f_hold_e2e`（10 案例）與 `test_parity_e2e` 直接於 26.04.1 runtime 執行：**全數 PASS**（並確認 `libchewing 0.11.0` 採延遲建立詞庫檔，不觸及 `~/.chewing` 或 `data/chewing`）。
  - `test_installer.py`（15 案例，Python 3.14.4）與 `SHA256SUMS`：**PASS**。
  - 主機 GCC 15.2.0 (`-O2 -Wall -Wextra -Werror`) 單元測試：`u_f`、`u_app`、`u_oll` 編譯並通過；`u_lex` 觸發 GCC 15 `<variant>` `-Werror=maybe-uninitialized`（Noble 24.04 GCC 13.3.0 下已通過）。
- **日誌 SHA-256**：
  - `unit-tests.log`: `d3b1a5fe4c1c4af9b601a6c821e52a0dc0bb24f2c6f23e5a8b0ec101701ef1f4`
  - `e2e-tests.log`: `54a8b88a22b53d1905f21a754a6c6db73cf157c00bea606164e40df47cc4fb7d`
  - `smoke.log`: `ed97320cad145a6242a3b1a98bd619b1af794286ac4d4ef360964db420f7f1f7`
  - `installer-test.log`: `c9df2dfb3bc9e82c2c88f3ef52de320cad97acfc8165092f437743dab11dc71f`
  - `installer-noble-test.log`: `607495b440ea2682d37940590306e09fa83a622be4a8050ee4b02fbcae7bd052`
  - `package.log`: `a2c31fd578b32d1791ba61feb5ba0ec7bebe3b205e7a275915486a14f4fc9ca6`
