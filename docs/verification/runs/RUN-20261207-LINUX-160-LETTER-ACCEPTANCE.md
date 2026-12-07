# Linux 1.6.0 字母候選：整合驗收

更新時間：2026-12-07T13:28:24+08:00

## 範圍與來源

本次新增可由使用者維護的 A–Z 單字母候選，接續使用者已確認整體可用的 1.5.2-dev.ubuntu.1。
APP 設定保留；WorkstationY GNOME／Wayland 共享 gnome-shell 程式識別導致自動切換失效，依使用者要求暫緩修正。

來源位於隔離 feature/linux-letter-variants，基線 8ad77ec。版本為 1.6.0-dev.ubuntu.1，尚待使用者安裝實測。
Noble 24.04 PRoot Release 編譯，上游 fcitx5-chewing 918156ad0157da66a8fd1afff5fbcad40e38a85b；
同一 module 在 Ubuntu 26.04 主機回歸。這不是原生 24.04 桌面驗收。
Module SHA256：ede3cddbc9ed900668172763c794425ca709c87c8d6bada0bf36a1225d11e42f。

## 功能

- Shift＋字母英文組字的單字母階段顯示候選；原文固定第一順位。
- A 內建 a、Å、α；L 內建 l、Λ、λ；全部 26 字母共 283 筆設定候選。
- 大小寫共用表，完全相同原文去重；Tab／上下選取，Enter 或空白明確提交，空白附加空格。
- 續打第二字母、編輯、F 手勢均以原始輸入為準，不將未採納的候選黏入原文。
- 直接英文直輸保持原行為；既有首字母判定、Shift＋F 大寫優先與 F 層保留。
- 「字母候選」頁支援新增／編輯／移除／排序／重設／JSON 匯入匯出，使用本頁「儲存字母候選」。
- 使用者表位於 XDG_CONFIG_HOME/ai-chewing/letter-variants.json；不存在才使用包內預設。
- 無效、無法讀取或 symlink 設定停用此表並保留原檔；明確修復才備份寫入。
- 舊工程詞庫的兩字元規則、私人詞庫與 APP 設定未改寫。

## 實際驗證

Noble24.04 與 host26.04 各通過整合 34 組 suite invocation，逐組結果及原始日誌見 linux-160-letter-acceptance/。
其中新 native 單元 99 cases、新 pipeline 初版 74 cases。
專項代理後續補入空白確認與 GUI Save 真實檔案重載；較新版 pipeline 計數以專項報告為準，不重複加總。

每個環境另通過設定 backend：settings_store 12、app_rules 18、keybindings 7、engineering_exchange 16、update 8、letter_variants 26。
GTK 視窗、私有 D-Bus Save 與 native 讀同 bytes 的專項證據另存相鄰報告。
父代理獨立核對最後 GTK 截圖，儲存按鈕、固定原文列與新增／排序／匯入匯出按鈕可見。
父代理核對生成來源中的對應 adapter 檔案與本分支相同、stage 資源與產品來源一致。另從上游同 commit 建立乾淨 clone 並重新執行最後 prepare_source.py，排除 .git 後所有生成檔案逐 byte 相同。

重跑全套指令（一次 Noble compile，host reuse 同一份 binary）：
~~~sh
bash packaging/linux/ubuntu24/run_final_tests.sh GENERATED_SOURCE BUILD UNIQUE_LABEL compile
bash packaging/linux/ubuntu24/run_final_tests.sh GENERATED_SOURCE BUILD UNIQUE_LABEL reuse
bash packaging/linux/ubuntu24/test_settings_backends.sh NEW_ISOLATED_OUTPUT
~~~

## 待使用者實測

實體鍵盤、現有應用中的字母候選選取／位置、個人設定編輯保存，以及本包桌面升級為 NOT_RUN。
使用者自行安裝；本輪未安裝／重啟 IME，未修改私人詞庫或 Kanata，未 merge／push／tag／Release。
建置成功與隔離 GTK／D-Bus 測試不代表 live Wayland 桌面已驗收。
