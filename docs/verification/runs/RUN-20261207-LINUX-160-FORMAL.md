# Ubuntu 1.6.0 正式版整理與發布驗收

更新時間：2026-12-07T13:41:32+08:00

使用者明確要求「請整理後發佈正式版」。本次授權範圍是 Linux Ubuntu 1.6.0 正式包、Linux 來源分支、ubuntu-v1.6.0 tag 及 GitHub Release。
不更動 Windows／Mac 產品，不整併共享 main，不安裝或重啟使用者輸入法。
保留既有 APP 設定；GNOME／Wayland 共用 gnome-shell 的 APP 自動切換限制依使用者決定暫緩。

## 來源與包

- 原驗收基線：feature/linux-letter-variants 51ea38a，1.6.0-dev.ubuntu.1。
- 正式來源：release/linux-1.6.0，封裝 commit d2949b1e407f8717c6d4ad456cdc37cf0dc884f5。
- 預定 tag ubuntu-v1.6.0 指向封裝 commit。此驗收文件是封裝後的文件提交，不改動包內產品。
- 交付：/home/defu/Documents/project/releases/AI-Chewing/1.6.0/AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz
- 大小 729912 bytes；SHA256 59d4cf8a9ae854571a29c70a9becc972d56bd1d6e538ceacfc2d44fa4374db05。
- 原生模組 SHA256 ede3cddbc9ed900668172763c794425ca709c87c8d6bada0bf36a1225d11e42f，與已測 dev.ubuntu.1 完全相同。
- 65 項 manifest 全部驗證；47 份 corresponding-source 與實際生成來源逐 byte 相同。
- 只變更版本識別、Linux 安裝說明、版本說明與測試資料；native source、預設字母表、英文／工程字典與既有設定邏輯均未改變。
- 更新 README 的 Linux 入口與 docs/release/INSTALL_LINUX.md，移除過時的原地 patch／直接刪 addon 說明。
- 沿用 previews 資料夾以確保升級相容；正式說明明確指出名稱不代表測試版。

## 實際驗證

1. 最終正式 archive 解包後，兩環境 installer 各執行 54 項：53 PASS、1 SKIP。
   SKIP 為「同數字正式版不可被預覽版降級」，該測試只適用正在測試 preview installer；正式版不適用。
   包含 1.5.0、1.5.1、dev3、dev4、1.5.2-dev.ubuntu.1 與 1.6.0-dev.ubuntu.1 的真正舊包來源，
   其中新案例保留使用者字母候選順序與精確 bytes。
2. 正式版資源與模組在私有 GTK／D-Bus 中各 9 PASS，GUI 寫入後用同一 bytes 進 native pipeline，各 77 PASS。
3. 更新檢查 8 PASS，確認同數字 preview 可升級正式版，正式版不反覆通知同版本。
4. 正式版 native module 沿用已驗證 binary，因此原雙環境 34 組核心、99 字母單元、
   26 GTK 字母頁／39 既有 GUI 等紀錄仍有對應 identity。沒有宣稱這些完整套件本輪全部重跑。
5. Mac 傳輸副本經 SHA256SUMS.txt 驗證相同，供 GitHub 上傳。

第一輪正式 installer 測試中，「較新版本」fixture 寫死 1.6.0，恰與本版相同，因此正確的同版重裝成功被測試誤判為失敗。
已改為依被測版本產生更高 patch 的 fixture，產品安裝邏輯未改；保留首輪與修正後日誌。
更新測試來源後重封裝，最終包與先前正式候選只有 BUILD_COMMIT、checksum 與 corresponding-source 壓縮容器不同；
對應來源內容與所有 runtime bytes 相同。最終 archive installer 已重新驗證。

Noble 為 24.04 非 root PRoot；不是原生 24.04 桌面。26.04 為 WorkstationY 主機上的隔離 HOME／XDG。
所有測試及暫存位於 Project。私人詞庫未讀、未改，Kanata 未動。
使用者授權正式發布不等於逐項實體鍵盤測試；新字母功能實體鍵盤／live Wayland 與真實 Ollama 仍 NOT_RUN。

## 發布狀態

發布核對時間：2026-12-07T13:46:55+08:00

已正式發布 [AI新酷音 Ubuntu 1.6.0](https://github.com/edwardhome/chewing-kanata-lab/releases/tag/ubuntu-v1.6.0)。
GitHub Release ID 471862044，draft=false、prerelease=false，published_at=2026-12-07T05:45:43Z。
ubuntu-v1.6.0 的 annotated tag object 為 4ab3b4358ed28688ad3c28c585888700e0817f24，
解析後 commit 為 d2949b1e407f8717c6d4ad456cdc37cf0dc884f5，與包內 BUILD_COMMIT 完全一致。

兩份附件均 uploaded：
- AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz，729912 bytes，
  SHA256 59d4cf8a9ae854571a29c70a9becc972d56bd1d6e538ceacfc2d44fa4374db05。
- SHA256SUMS.txt，108 bytes，
  SHA256 fc2e24d6c61d6cb941cd1b17055cd933f06766323fcbe3f39497729209dff201。

發布後從 GitHub 重新下載兩份附件，比對原本上傳檔案逐 byte 相同，
伺服器回報 digest 與本機 SHA256 相同，SHA256SUMS.txt 檢查通過。
release/latest 仍為 Windows v1.5.0；Linux 發布使用 make_latest=false。
API 核對結果與交付狀態保留在 linux-160-formal/ 的 JSON，未包含認證資訊。

最初 GitHub CLI 登入 HTTP 401，使用者完成裝置登入後發布成功。
沒有重建原生引擎、變更既有 tag、改動共享 main 或安裝／重啟使用者輸入法。
