# Linux 安裝升級修正

更新時間：2026-12-07T10:23:35+08:00

## 現象與證據邊界

使用者回報 1.5.1 安裝後沒有錯誤訊息、回到一般新酷音。本報告不將這個實機現象直接歸因於單一錯誤。已在合成 HOME 確實重現：真 1.5.0 包安裝後，真 1.5.1 安裝器因既有 AI 新酷音註冊而退出，要求先使用舊安裝器移除註冊。baseline-upgrade-failure.log 保存原始訊息。

舊流程需要先移除再安裝，存在 AI 輸入法暫時沒有註冊的區間。本修正保留舊註冊直到新包完整準備完成，更新過程不用先 remove。實機當時的 Fcitx 載入與 profile 診斷另由主代理記錄，不能把合成測試當作重現實機的全部因果。

## 實作

產品候選版本：1.5.2-dev.ubuntu.1。修改 install-preview.py、test_installer.py；新增 resources/installer_state.py，已列為包的必需資源。

1. 新包先核對 manifest、GTK 依賴及面板預計操作。check 明示面板尚未執行、目前註冊版本，以及檢查不代表目前已選中 AI 新酷音。
2. 安裝器驗證既有版本包的 manifest 與原生註冊格式。只更新同產品、同主要版本且不較新的已知格式；自訂改寫、混合版本、不完整／損壞包、符號連結及其他程式檔案保持不變並報錯。
3. 舊版本程式與資源保持原檔。新版本先寫入同檔案系統的臨時目錄，完整驗證後再改名到最終版本目錄；複製失敗不留下半套版本阻擋重試。
4. 三個註冊分別以原子替換更新，不先刪除。交易前保留精確原始 bytes、版本與 hash；寫入失敗時回復已寫入項目。另一程式在交易途中改寫的內容不被 rollback 覆蓋。
5. 安裝與移除使用同一把安裝鎖；同版同包再執行為成功且不重複建立備份。同版不同內容不覆蓋，較新版本不降級。相同 X.Y.Z 的穩定版高於 dev.ubuntu.N。
6. 面板失敗保留原輸入法註冊，可直接重試。設定、私人詞庫與 Kimpanel 不因升級或移除而刪除；安裝器不重啟 Fcitx、不修改 profile 或自動切換輸入法。

註冊備份在 XDG_DATA_HOME/ai-chewing/registration-backups/<版本>-<唯一值>/。舊版本包保留於 ai-chewing/previews/<舊版本>/。這是每檔原子替換加錯誤回復，不宣稱三個檔案具備檔案系統跨檔單一原子性，也未驗證突然斷電／SIGKILL 後的自動回復。

真 dev.ubuntu.3／4 的註冊名稱含 Preview 且沒有設定 launcher，本次僅加入這兩個有真包證據的舊模板。版本字串能解析不代表所有歷史 development 包都可自動升級。

## 驗證

| 項目 | Ubuntu 26.04 | Noble PRoot 24.04 |
|---|---:|---:|
| 安裝器完整測試 | 52 PASS | 52 PASS |

其中必需資源契約為 32 個資源逐一缺檔，在 check／install 兩種模式拒絕，共 64 個子情境，不另加到 52 項數目。

使用既有真 1.5.0、1.5.1、1.4.0-dev.ubuntu.3、1.4.0-dev.ubuntu.4 包建立合成舊安裝，再執行升級。驗證舊包位元保留、設定與兩種私人詞庫 sentinel 不變、三註冊備份精確、同包重試、自訂／混合／損壞／連結／降級拒絕、面板失敗重試、複製失敗不留半包、註冊中途寫入失敗回復，以及 rollback 保留外部新修改。

另對 WorkstationY 真正 installed 1.5.0 執行唯讀 inspect_registration：辨識 1.5.0 與三個標準 managed 註冊成功。只讀取版本程式包與註冊，未讀取私人詞庫，未修改或切換 live 輸入法。

測試候選為既有 1.5.1 包的隔離副本，替換新安裝器／helper 並重算 manifest；不將這個候選當成整合後新 F／APP 引擎已驗收。最終包由主代理另行測試。全部 HOME/XDG/TMPDIR 位於 Project，下層測試不安裝主機桌面；Noble 使用非 root PRoot。

早期 host-1 的新版測試 helper 將 manifest 換行寫成字面反斜線，導致構造的未來版本 fixture 拒絕；修正測試資料後最終完整通過。未修改產品 manifest 驗證以遷就錯誤 fixture。

## 證據與重用

原始工作目錄：/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-151-installer-verify。

正式日誌：linux-install-upgrade/{host-final,noble-final,baseline-upgrade-failure}.log。

測試入口：python3 packaging/linux/ubuntu24/test_installer.py BUNDLE/install-preview.py。

可用環境變數指定真舊包：
- AI_CHEWING_TEST_PREVIOUS_BUNDLE：previous-150。
- AI_CHEWING_TEST_PREVIOUS_151_BUNDLE：previous-151。
- AI_CHEWING_TEST_PREVIOUS_DEV3_BUNDLE：previous-dev3。
- AI_CHEWING_TEST_PREVIOUS_DEV4_BUNDLE：previous-dev4。

未設定這些變數時，測試以當前包建立相同註冊契約的合成版本；不得把那種跑法描述為再次使用真歷史包驗證。
