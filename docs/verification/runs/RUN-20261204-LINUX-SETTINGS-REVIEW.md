# Linux GTK 與設定存取獨立複審

更新時間：2026-12-04T16:39:35+08:00

## 範圍與證據

全程不讀取 live 設定或私人詞庫。Fcitx 真 D-Bus 驗證使用 Project 下私人 HOME/XDG、私人 session bus、Xvfb 與短命 Fcitx 程序。使用當時已建置的 validation/build-3 addon（GetConfig 提供32個值）檢查真實序列化，不代表其後 final native 所有功能再次驗收。原始腳本及證據保留在 work/gui-final-review。

- GetConfig 實際回傳值／schema，GTK依schema生成欄位，SetConfig 的 (sv)/a{sv}、回讀與 ReloadAddonConfig：PASS，見 dbus.log。
- Noble 真 libchewing capability probe：GTK 停用 SortCandidatesByFrequency／ConversionEngine，移除 Colemak 等未支援layout並保留THL：PASS，見 capability-ui.log。不是FakeController自行假造capability。
- 當次檔案快照 store 8案、GTK 11案（Noble Xvfb）通過；後續GUI增加功能的最終測試由parent報告另列。
- chttrans 真GetConfig/SetConfig巢狀字典，切換ai-chewing時保留其他IM與所有其他設定：PASS，見 chttrans-dbus.log。
- 未接使用者桌面，以上不代表 Wayland、實體鍵盤與輸入位置的人工驗收。

## 發現並補齊的資料保護問題

過期managed詞庫表單，原本會在另一視窗已更新註解後，再把舊註解寫回。原preview_edit只讀當下revision，因此approve的CAS僅保護預覽之後，沒有保護使用者載入表單之後。純synthetic反證見stale-managed.log。

已在parent ai_chewing_lexicon.py新增preview_edit(expected_revision=...)：既有store於writer lock內檢查GUI載入revision，傳None也代表預期空store而非省略。未建立的store保持preview不落地，approve仍核對empty base。

另補load_snapshot()->(value,status)，從同一次_state讀取取得表單及revision，避免分開load/status中間有外部寫入而湊出舊內容＋新revision。GUI由app_defaults接入。新增5案，包括較新註解保護、過期刪除拒絕、empty revision、writer lock以及讀取途中另一writer修改；既有26+新增5共31案，Noble/host均通過。見managed-revision-*.log。

## 對齊分類

Windows參照為1.5.0 release-150 replay-preferences/src之App.tsx、UnifiedLexicon.tsx、Recovery.tsx、Updates.tsx。當次review的剩餘portable缺口（parent後續補齊需看最終報告）：managed逐項匯入/全量覆蓋/完整內容預覽/類型篩選/分頁、既有中文關聯摘要；輸入恢復與預設簡體已另由safe-recovery交付；更新只有latest tag與發布頁，未比較update_available或提供平台asset直連。

Windows色彩、font與cand_per_row交給Fcitx classicui或GNOME Kimpanel，是OS呈現映射；外開classicui設定不等於逐欄相同。TSF sync_lang_mode_openclose沒有等同Linux核心語意；Linux需要保留addon以提供英文F層。Noble0.6缺排序/模糊轉換/Colemak等屬實測後端能力限制，host0.11有支援。Windows config.tsx中的隱藏legacy欄位不應直接算作v1.5 UI缺項。

所有parent GUI檔保持唯讀；我只依授權修改managed backend/test與另交付safe-recovery新檔。
