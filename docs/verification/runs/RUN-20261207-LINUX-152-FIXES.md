# Linux 1.5.2-dev.ubuntu.1 修正驗證

更新時間：2026-12-07T10:32:38+08:00

## 範圍與交付界線

回應使用者三項問題：1.5.1 安裝後無訊息退回一般新酷音；設定頁找不到或無法新增終端機／檔案總管；Shift＋字母開始英文組字，放開 Shift 後長按 F 失效。

隔離工作樹：/home/defu/Documents/project/ckai-ubuntu24-build/work/linux-151-fixes，分支 fix/linux-151-install-app-f，基準 7cbb396。只修改 Linux adapter 與 Ubuntu 包裝／測試，不修改 Windows、Mac、共用 main、Kanata 或私人詞庫；不安裝、重啟或切換使用者輸入法。本次先交 1.5.2-dev.ubuntu.1 供使用者實機驗收，不移動既有 tag 或發布 Release。

## 現場證據與修正

### 安裝

指定時段 Fcitx 日誌顯示：

- 2026-12-07T10:01:22+08:00：Group Item ai-chewing in group Default is not valid. Removed.，群組接著只剩 keyboard-us 與 chewing。
- 2026-12-07T10:05:08+08:00：重新載入 ai-chewing。核對本輪 live PID 121718 仍映射 1.5.0，三個註冊也屬 1.5.0。

這證明曾退回一般新酷音，不能單憑日誌斷定那次安裝的每一步。隔離重現另證明：舊 1.5.1 安裝器拒絕既有 1.5.0 註冊、要求先移除，造成先 remove 後 install 的空窗風險。新安裝器先核對與備妥新包、保留舊包、備份三個註冊，再逐檔原子替換；捕捉到寫入錯誤時回復未遭外部改寫的舊註冊。未測突然斷電／SIGKILL 自動回復，不宣稱跨檔單一交易原子性。

詳見 RUN-20261207-LINUX-INSTALL-UPGRADE.md。check 不代表桌面已載入新版；安裝成功會列版本與需重新登入／選擇 AI新酷音的步驟。

### APP 設定

保留原生 Fcitx GetConfig schema，在其設定頁增加 ExternalOption「開啟完整設定（APP／F 分層／詞庫）」，依實際載入 module 對應同版資源，不以 PATH 猜測其他版本。QProcess 直接啟動 /usr/bin/python3 -B，不經 shell。

完整設定的應用程式頁新增終端機／檔案總管按鈕、可搜尋 APP 清單、明確模式開關與套用提示。Ghostty 加入新安裝預設；既有自訂規則保留。同一 APP 的 desktop／process／StartupWMClass 識別碼分組更新與移除；既有相衝設定顯示不一致，須使用者確認變更。通用 env／flatpak／python 等 launcher 不被當成個別 APP 別名。

APP 原生執行路徑未重寫；實際模組 pipeline 20 情境驗證焦點切換、保留手動模式、組字／F／Caps Lock 保護與別名更新。

### Shift 英文 F 分層

根因是 F eligibility 明確排除非空 ASCIIComposition。新行為允許原生候選未開啟時，在 Shift 英文組字內進入延遲 F 層；短按 f 和 Shift+F 大寫優先仍保留。

F 預覽／符號接在原始英文組字之後，放開 F 後仍可編輯，明確 Enter／空白才確認；不暗中接受英文候選預覽、不清除原文。未使用長按恢復一次 f，使用後刪空不補 f，F 層多按退格不刪除既有英文。焦點、reset 或修飾鍵取消不把內容重播到新欄位。自訂 Unicode 符號與度數退格保留完整 UTF-8，合計上限 256 字元。

同一新測試對舊 1.5.0 module 在第 4 個長按情境確實 assertion 失敗（baseline-f.log）；新版通過 18 個實際 Fcitx 事件／timer 情境，包含另一 input context 與候選原文保留。

## 最終引擎驗證

Noble 24.04 非 root PRoot Release 建置；同一份 ELF AMD64 module 在真 Ubuntu 26.04 host 重跑。PRoot 不是原生 Ubuntu 24.04 桌面。

| 項目 | Noble 24.04 | Host 26.04 |
|---|---:|---:|
| run_final_tests.sh suite invocation | 32 PASS | 32 PASS |
| Shift 英文 F pipeline（包含上列） | 18 PASS | 18 PASS |
| APP pipeline（包含上列） | 20 PASS | 20 PASS |
| 雙 Shift pipeline（包含上列） | 32 PASS | 32 PASS |
| 打字設定 pipeline（依 libchewing 能力） | 33 PASS | 34 PASS |
| F 舊回歸／原1.4回歸（包含上列） | 10／24 PASS | 10／24 PASS |
| 設定後端：store／APP／鍵位／交換／更新 | 12／18／7／16／8 PASS | 12／18／7／16／8 PASS |
| Kimpanel 合成測試 | 24 PASS | 24 PASS |
| 真 GTK 設定 dialog（FakeController） | 39 PASS | 39 PASS |
| 私有 D-Bus 與真 GTK 設定儲存／重載 | 17 PASS | 17 PASS |
| 真 Qt 原生設定按鈕與 argv oracle | NOT_RUN | 2 PASS |

32 組另含原生詞庫存取 5 加無 Ctrl 控制組、1152 XKB 比對、managed backend 31、Ollama lifecycle 4、隔離上下文與 packaged module 等。它們不是 32 個單一 assertion；不重複累加表內子情境。

最終 module SHA256：db31d79ec0492ddc38dce2b1373c636b5d57b59f571def2fbb9f2ca44c306434。

完整日誌在 linux-152-fixes/。第一次入口 patch 將 module helper 直接放在 header config constructor，造成獨立 pipeline harness link error；改成 schema-only option、由 engine constructor 設定 command 後，全新 source-final-v2／build-final-v2 重建並全套通過。失敗日誌保留，不將舊 run 說成成功。

## 重用入口

Project 下的 ckai-ubuntu24-build/enter-test-user.sh 是非 root Noble 入口。

~~~sh
python3 adapters/fcitx5/ubuntu/prepare_source.py NEW_PINNED_UPSTREAM
cmake -S NEW_PINNED_UPSTREAM -B NEW_BUILD -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build NEW_BUILD --parallel 2
python3 packaging/linux/ubuntu24/prepare_resources.py NEW_BUILD/src/resources
ln -s src/resources NEW_BUILD/resources
DESTDIR=NEW_BUILD/stage cmake --install NEW_BUILD
bash packaging/linux/ubuntu24/run_final_tests.sh NEW_PINNED_UPSTREAM NEW_BUILD unique-label compile
~~~

同一已編譯模組與 harness 可在 host 使用完整 host 路徑、全新 label、reuse 重跑。所有 HOME／XDG／TMPDIR 隔離於測試目錄；不碰真實私人詞庫。

## 尚待驗收

最終封裝與包級安裝測試另記錄於封裝報告；GTK／private D-Bus 詳細證據見 RUN-20261207-LINUX-APP-SWITCH.md。使用者桌面安裝、真實鍵盤、跨應用實際識別碼／模式、Wayland/X11 新入口與真 Ollama 本輪均 NOT_RUN。既有 Kimpanel 實機通過不等於本次三項修正已由使用者驗收。

使用者安裝時直接執行新包的 install，無須先移除舊註冊；存檔並重新登入後，確認選取「AI新酷音（Ubuntu）」，再驗三個問題。若桌面仍使用一般「新酷音」，它不具備這些 AI 附加設定。
