# Linux 1.6.0-dev.ubuntu.1 封裝與升級驗收

更新時間：2026-12-07T13:32:17+08:00

## 交付

- 封裝來源提交：f4ca6da3b5e2b2d345d0a4dd389be40626134cb0，隔離 feature/linux-letter-variants。
- 檔案：/home/defu/Documents/project/releases/AI-Chewing/1.6.0-dev.ubuntu.1/AI-Chewing-Ubuntu24.04-amd64-1.6.0-dev.ubuntu.1.tar.gz
- 大小：729944 bytes。
- Archive SHA256：72258765102190ad69483926600204af9511117d300d6dd22346ac07ab383558。
- Module SHA256：ede3cddbc9ed900668172763c794425ca709c87c8d6bada0bf36a1225d11e42f。
- 原包解壓後 65 個 manifest 檔案逐一通過 SHA256；47 個 corresponding-source 檔案與生成／建置來源逐 byte 相同。
- resources/BUILD_COMMIT 與封裝來源一致；bundle module 與 34 組 suite 使用的 module 相同。
- 全部 stage 中對應 runtime 資源與包內檔案逐 byte 相同。GUI／native 產品碼 freeze 後才封裝。

本報告提交晚於封裝來源，只有驗收文件與證據；不重新打包或改動已驗收 archive。

## 升級測試

對最終 archive 解出的 install-preview.py，Ubuntu 26.04 主機及 Noble 24.04 非 root PRoot 各通過 **53 項** installer 測試。
真正的先前安裝包 1.5.0、1.5.1、1.4.0-dev.ubuntu.3、1.4.0-dev.ubuntu.4 與 1.5.2-dev.ubuntu.1 全部先核對原 manifest。
透過 AI_CHEWING_TEST_PREVIOUS_*_BUNDLE 傳入原包路徑，沒有拿本版重新命名假裝升級來源。
新增案例驗證從已接受 1.5.2 preview 升級後，合成的自訂字母設定 bytes 原樣保留，註冊備份記錄正確舊版本。
既有失敗回復、破損包拒絕、異動註冊保留、依賴錯誤與合成私人詞庫保留測試亦通過。

重跑命令可參考本報告相鄰 linux-160-package/run_installer_acceptance.sh。
所有安裝案例只作用於 Project 下的臨時 HOME／XDG，未安裝到使用者帳號。

## 現用環境唯讀檢查

最終包的 check 模式於目前桌面資訊下通過，顯示可直接由 1.5.2-dev.ubuntu.1 升級到 1.6.0-dev.ubuntu.1。
前後核對 addon／inputmethod／launcher 註冊、native 設定 checksum，全部相同；使用者 letter-variants.json 仍未建立。
Fcitx PID 205265 未重啟，載入的仍是 1.5.2-dev.ubuntu.1，SHA256 db31d79ec0492ddc38dce2b1373c636b5d57b59f571def2fbb9f2ca44c306434。
未讀私人詞庫，未變更 Kanata、APP 規則、桌面擴充或 Mac／Windows。

## 使用者操作

WorkstationY 已有解壓目錄，可直接執行：
~~~sh
cd /home/defu/Documents/project/releases/AI-Chewing/1.6.0-dev.ubuntu.1/AI-Chewing-Ubuntu24.04-amd64-1.6.0-dev.ubuntu.1
python3 install-preview.py install
~~~

由使用者存檔後重新啟動 Fcitx5 或登出／登入，再選 AI新酷音（Ubuntu）。
開啟「AI新酷音設定」→「字母候選」，選 A–Z，新增／編輯／排序後按「儲存字母候選」。
JSON 匯入／匯出可自行備份；升級不覆寫使用者表。
注音模式按 Shift＋A，Tab 或上下鍵選 a／Å／α，Enter 確認；接續第二個字母回到普通英文補全。
按 Shift＋L 同樣可選 l／Λ／λ。純英文直輸仍保持原行為。

## 驗收範圍

核心雙環境各 34 組 suite；native letter 單元各 99、含 GUI 同 bytes 的 pipeline 各 77；
Python 字母後端各 26、GTK 字母頁各 26、既有 GTK 各 39、私有 D-Bus Save 各 9；
最終 installer 各 53。重疊案例不能重複加總。
細節與原始日誌見整合、native、GUI 專項報告。

本包實體鍵盤／live Wayland 字母候選與真實桌面升級仍 NOT_RUN，等待使用者安裝驗收。
APP 自動切換保留但暫緩修正。未 merge／push／tag／發布 GitHub Release。
