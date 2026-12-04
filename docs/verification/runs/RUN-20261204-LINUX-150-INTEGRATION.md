# Linux 1.5.0 整合驗證

更新時間：2026-12-04T16:40:46+08:00

## 最終原生模組

原生基準 `release/linux-1.5.0@9b08143` 加上本輪整合的原生新預設及 Recovery；最終封裝來源提交為 `9346bc4`，由包內 `resources/BUILD_COMMIT` 記錄。原生精確來源 SHA 清單為 `linux-150-integration/native-source.sha256`。

- 生成來源：`/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-150-validation/source-final-3`。
- Release 建置：`/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-150-validation/build-final-3`。
- 模組：`build-final-3/src/libai-chewing.so`。
- 模組 SHA256：`2658b4acd4537566ff64b6794cc355aec0f4ff9baf7cd2c7745eeb43759a0301`。
- staging：`build-final-3/stage`，僅 DESTDIR 複製，沒有安裝或重啟桌面。

來源從 pinned upstream `918156ad0157da66a8fd1afff5fbcad40e38a85b` fresh clone 生成；以 Noble PRoot 24.04 Release 工具鏈建置。同一份測試程式、模組與資源，在 Noble libchewing 0.6 與主機 Ubuntu 26.04 libchewing 0.11 分別執行。24.04 為 PRoot，不宣稱主機原生為 24.04。

共同 `prepare_resources.py` 將資源置於 `build-final-3/src/resources`；物件連結 harness 透過 `build-final-3/resources -> src/resources` 使用同一份資料。所有測試使用新的 HOME/XDG/TMPDIR，沒有存取 live 個人詞庫。

### 原生實際測試數

兩環境各 **31 個 suite invocation 全部 PASS**。各群組如下；大批 oracle 比對與功能組數分開計，不合併灌水。

| 群組 | Noble 24.04 | Host 26.04 |
|---|---:|---:|
| C++契約：F8、APP3、工程3、Ollama2、私人庫保護5、common4、managed3 | 28組 | 28組 |
| 英文 full-scan prefix oracle（包含於 common4） | 2,839 | 2,839 |
| 七種XKB布局、Shift/Caps對照，另含shortcut parser | 1,152 | 1,152 |
| 管理詞庫 Python 後端 | 31 tests | 31 tests |
| addon：F10、parity4、1.4回歸24、詞庫5、common7、managed3、native選字6 | 59組 | 59組 |
| 無Ctrl詞庫持久化負控制 | 1組 | 1組 |
| Ollama lifecycle（合成loopback服務） | 4組 | 4組 |
| Fcitx pipeline 雙Shift | 32組 | 32組 |
| 注音布局 | 19組 | 19組 |
| 打字設定（包含新預設與保留既存值） | 33組 | 34組 |
| 首字長按 | 23組 | 23組 |
| 未映射F | 15組 | 15組 |
| APP規則 | 15組 | 15組 |
| 部分設定保存 | 21組 | 21組 |
| 快捷鍵與精確原生忘詞 | 21組 | 21組 |
| 安全恢復中文 | 19組 | 19組 |
| 隔離詞庫/模組載入與170工程資源smoke | 2組 | 2組 |

Host 設定多一組，是 libchewing 0.11 支援三種 conversion mode；Noble 0.6 則驗證不支援時拒絕，不冒充同等 backend 能力。

管理詞庫原全套執行時為30 tests；之後新增 load_snapshot 原子讀取契約，另直接載入 build-final-3 bundled Python 後端於兩環境重跑31 tests全PASS（`backend31-host.log` / `backend31-noble.log`）。封裝前再由 prepare_resources.py 產生 fresh 資源比對，所有檔案hash與 build-final-3/src/resources 完全相同，無需替換；`final-resources.sha256` 記錄完整清單。

原生日誌：`linux-150-integration/noble/`、`host/`；`noble-results.txt`、`host-results.txt` 記錄每個 suite。`build-and-noble.log` 包含 Release 編譯及 staging。使用者桌面的 GUI／實體鍵盤、Wayland/X11 游標、實際 APP ID、真實 Ollama 模型均 NOT_RUN。隔離GTK/D-Bus與安裝包檢查另列，不把上述headless結果當作桌面驗收。

### 診斷與修正紀錄

新安裝預設為 PageSize9、ChoiceBackward=False、AutoShiftCursor=True、SpaceAsSelection=False。已有明確配置優先，不由安裝器覆寫。pipeline 同時核對 configuration 和 native context getters。

第一次套用新預設時，舊 userphrase fixture 將游標留在詞尾按Down，卻隱含向後選詞預設；改為向前選詞後只能看到尾字候選。已在「詞庫持久性」與「向後精確忘詞」fixture 明確指定 backward，既有 forward測試仍保留，沒有修改業務選字來遷就測試。失敗證據保留 `early-userphrase-fixture-failure.log`。

`source-final/build-final` 因新預設要求中止；`source-final-2/build-final-2` 曾全套通過，但之後新增真正Recovery safety gate，已由本次 `-3` 全套結果取代。早期hash不能用來指認本版最終模組。

### 共同資料與來源授權核對

與 Windows正式 `v1.5.0@70e1187ed247692a3843595576c852bbc2d1b0dc` 的 git object 位元核對：

- `words.tsv`：50,000行、736,383bytes，SHA256 `17a0ac8495e6208b530d36e3f8db8750cfc11d5adbb152d24be67ded3d614cd9`。
- `engineering-terms.json`：170項，SHA256 `be70906fe8ddeff6e6147000e25018a9b6ac867353a33edb51e558aa79129594`。
- 共同英文的 manifest、SCOWL、wordfreq與CC-BY-SA來源/授權文件隨附資源；未重下載資料。

`package_preview.py` 會封裝完整生成後來源（7個編譯單元、全部headers、CMake與LICENSES），資源Python以原始檔交付。最終archive逐檔核對與installer結果見後文。

### 可重用測試入口

- `packaging/linux/ubuntu24/test_headless.sh FRESH_UPSTREAM NEW_BUILD`：產生來源、Release build、共同資源、全部native tests與DESTDIR。
- `packaging/linux/ubuntu24/run_final_tests.sh GENERATED_SOURCE BUILD UNIQUE_LABEL reuse`：以相同已編譯模組/測試在host重播。compile模式則重新編譯harness。每輪拒絕重用既存測試目錄。

## 最終包、來源與安裝器驗證

交付包：`/home/defu/Documents/project/releases/AI-Chewing/1.5.0/AI-Chewing-Ubuntu24.04-amd64-1.5.0.tar.gz`。
SHA256：`057224ff283e1d451864bbd2f2e62cf559177753bd69f323aef4482aa2debef3`。

套件檢查 PASS（`linux-150-integration/package-audit.log`）：

- 52 個 manifest payload 檔案逐項hash相符，沒有缺漏、重複項目或bundle symlink。外層tar內容也與已核對的解壓目錄逐位元一致。
- 模組SHA與Noble/host測試之 final-3 完全一致，沒有重編譯後未測的模組混入。
- `corresponding-source.tar.gz` 含51個來源檔案項（含4個上游圖示symlink）；所有檔案位元與symlink目標均比對測試用 generated source。完整7個編譯單元、headers、CMake與LICENSES存在。
- LGPL文字、七個共同英文資料/授權/來源檔與XKB授權文件逐位元保存；50,000英文與170工程資源完整。
- `resources/BUILD_COMMIT` 指向 `9346bc4`。

安裝器於主機26.04及Noble24.04 **各26 tests PASS**。Noble使用 `proot -i 1000:1000`，沒有繞過installer禁止root的保護。測試複製真實完整bundle至`linux-150-validation/package-test`，每個測試建立獨立暫存HOME，只測試註冊/移除，不啟動或重啟桌面輸入法。

新增案例涵蓋check不改已安裝檔案、既存註冊、毀損拒絕及缺GTK提示；23個必需資源逐一移除連同manifest項目，在check/install兩模式皆拒絕，共46個子情境。每次檢查兩種合成私人詞庫sentinel不變，另測使用者工程詞/設定保存及symbolic-link保護。

Noble初次check測試曾因GTK import建立空`~/.cache`而觸發「整個HOME完全不變」fixture失敗；沒有變更註冊、設定、詞庫或安裝檔。修正fixture明確指定測試root內獨立`XDG_CACHE_HOME`，保留HOME/data/config全樹不變斷言，無需改installer或重包。最終兩環境26 tests全過，早期失敗日誌亦保留。

日誌：`installer-host.log`、`installer-noble.log`、`installer-early-gtk-cache-fixture.log`。本次只修改測試fixture與驗證文件，不改已封裝程式；正式包仍對應來源`9346bc4`。

