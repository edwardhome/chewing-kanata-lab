# Ubuntu 1.4.0 使用者詞庫持久化與 Ubuntu 26.04 `libchewing 0.11` 警告根因驗證

更新時間：2026-12-03（Asia/Taipei）  
開發分支：`fix/ubuntu-140-userphrase`（自 `c5aca2c` 分出，未合併 `main`、未推送、未建立 Tag／Release；共用開發目錄未更動）

---

## 1. Ubuntu 26.04 `libchewing 0.11` 警告根因與修正

### 根因診斷
- 在 Ubuntu 26.04.1 主機（`libchewing3 0.11.0-1`，Rust 版 libchewing）實測 `chewing_new2(nullptr, ".../userphrase.sqlite", nullptr, nullptr)`：
  - `libchewing 0.11.0-1` 依副檔名 `.sqlite` 分派至 SQLite 後端，因該套件編譯未啟用 sqlite3 後端，立即於 stderr 輸出 `[ERROR chewing::editor] Failed to load user dict: other error` 並退回純記憶體字典。
  - **實際影響**：即使呼叫 `chewing_userphrase_add` 或 `Ctrl+2` 加詞後正常 `chewing_delete(ctx)`，`userphrase.sqlite` 檔案不會建立，重開引擎後 `chewing_userphrase_lookup` 回傳 `0`（加詞全部遺失）。
  - 相對地，傳入 `userphrase.dat` 時，`libchewing 0.11.0-1` 以原生 `TrieBuf` 格式無警告建立檔案並持久化；Ubuntu 24.04 的 `libchewing 0.6.0`（C 版）亦支援任意路徑以 SQLite 開啟與持久化 `userphrase.dat`。

### 修正內容
- `adapters/fcitx5/ubuntu/prepare_source.py`（`getChewingContext()`）：
  - 新建立詞庫預設使用 `XDG_DATA_HOME/ai-chewing/userphrase.dat`（同時相容 `libchewing 0.6.0` 與 `0.11.0`，零警告且完整持久化）。
  - 若 `userphrase.dat` 尚未存在而既有 `userphrase.sqlite` 已存在，仍保留使用既有的 `userphrase.sqlite`，不破壞既有 24.04 使用者詞庫。
- `adapters/fcitx5/ubuntu/test_isolated_context.cpp`：檢查 `ai-chewing/userphrase.dat` 或 `ai-chewing/userphrase.sqlite` 存在且隔離於原版 `~/.chewing`、`XDG_DATA_HOME/chewing`。
- `adapters/fcitx5/ubuntu/test_userphrase_e2e.cpp` 與 `packaging/linux/ubuntu24/test_headless.sh`：
  - 新增真實 `fcitx::Instance` + `ChewingEngine` 端到端加詞回歸測試，涵蓋 `Ctrl+2/3/4/5`（向前加詞 `AddPhraseForward = true` 搭配 `Home`）與向後加詞（`AddPhraseForward = false`），銷毀並重建引擎後以原生候選列表（`Down` -> `ChewingCandidateList`）驗證讀回，並驗證與英文／化學工程目錄及原版個人詞庫完全隔離。

---

## 2. 實際測試環境與結果

### Noble 24.04.5 LTS PRoot（`GCC 13.3.0`、`Fcitx5Core 5.1.7`、`libchewing 0.6.0`）
執行指令：
```bash
/home/defu/ckai-ubuntu24-build/enter.sh bash -c "bash /work/ubuntu-140-userphrase/packaging/linux/ubuntu24/test_headless.sh /work/userphrase-verify/upstream-src /work/userphrase-verify/build"
```
- Release 編譯與 staging（固定上游 `fcitx5-chewing 5.1.1` `918156ad`）：**PASS**
- C++ 契約測試：**16 組 PASS**（`f_hold` 8、`app_rules` 3、`engineering_lexicon` 3、`ollama` 2）
- `test_f_hold_e2e`：**10 項 PASS**
- `test_parity_e2e`：**4 項 PASS**
- `test_140_e2e`：**24 項 PASS**
- `test_userphrase_e2e`：**5 項 PASS**（`Ctrl+2/3/4/5` + 雙向游標 + 重建讀回 + 隔離）
- `test_ollama_lifecycle`：**4 項 PASS**
- `test_isolated_context`：**PASS**

### 主機 Ubuntu 26.04.1 LTS（`libchewing3 0.11.0-1`、`Fcitx5 5.1.19-1`）
以相同建置物件原生執行於隔離暫存目錄（無任何 `Failed to load user dict: other error` 警告）：
- `test_f_hold_e2e`：**10 項 PASS**
- `test_parity_e2e`：**4 項 PASS**
- `test_140_e2e`：**24 項 PASS**
- `test_userphrase_e2e`：**5 項 PASS**（`userphrase.dat` 持久化跨重建驗證通過，零警告）
- `test_isolated_context`：**PASS**
- `test_installer.py`（針對 `1.4.0-dev.ubuntu.2` 候選包）：**19 項 PASS**（`Ran 19 tests in 0.441s -> OK`）

### 候選套件（未發布／未安裝／未打 Tag）
- `/home/defu/ckai-ubuntu24-build/work/userphrase-verify/package-dev2/AI-Chewing-Ubuntu24.04-amd64-1.4.0-dev.ubuntu.2.tar.gz`
- SHA-256：`8a6818beafaa2a0a99bd5cd31405886087b9bb916cc7905e227ea456d2df3af5`
- 既有 `1.4.0-dev.ubuntu.1` 產物與 `/home/defu/Documents/project/chewing-kanata-lab` 共用目錄均未更動。

### 仍為 `NOT_RUN` 項目
- 桌面實鍵、Wayland／X11、候選窗、跨應用切換、真實本機 Ollama daemon（交由使用者安裝驗收，不宣稱 `1.4.0` 正式版就緒）。
