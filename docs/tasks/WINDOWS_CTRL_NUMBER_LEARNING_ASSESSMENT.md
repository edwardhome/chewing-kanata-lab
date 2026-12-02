# Windows Ctrl＋數字詞組記憶評估

評估時間：2026-12-02T18:35:00+08:00
狀態：唯讀程式審查；尚未實機重現。與 1.3.2 提示窗正式版獨立，不混入新修正。

## 使用者回報

Ctrl＋2／3／4／5 有成功提示，但重新輸入找不到。尚待區分同一視窗立即重打、換應用程式或重建輸入引擎後不見；不將猜測當成實機根因。

## 已核對的程式行為

固定來源：Windows TSF `f192c2b9e0b85c8fb01d5a80441d5c63a168b972`；Cargo.lock 的 libchewing `ec7f595ea7726fa06a9493e819b81669eba605a5`。評估沒有讀取或修改個人詞庫。

1. Windows 組字時接收 Ctrl＋數字；鍵碼轉換先去除 Ctrl 做 ToAscii，再保留 Control modifier。共用候選 handler 遇 Ctrl 會放行，沒有把 Ctrl＋2 直接當第 2 個候選。
2. libchewing 的 Selecting 狀態遇 Control 會 Bell，不走加詞；這能解釋候選選單開著時無法加詞，但不能單獨解釋已顯示「加入：某詞」的回報。
3. 「加入：某詞」由 learn_phrase_in_range_notify 產生，表示已加入當前 editor 的記憶體 UserDict；候選 CompositeDict 共用這份資料。這不是持久儲存成功的證明，也不保證升為自動首選。
4. 預設 phrase_choice_rearward=false。游標在組字尾端開候選時，PhraseSelector::init 往前選字的分支從 cursor-1 開始，範圍可能只有最後一字。剛存的 2～5 字詞不會出現在單字候選範圍。預設 sort_candidates_by_frequency=false，使用者詞接在既有候選後，可能不在首頁。這是「同一 editor 立即找不到」的優先驗證方向，尚未證實是本次根因。
5. isolated_editor 傳 ChewingDev\chewing.dat 給新版 Editor::chewing；新版把它視為資料夾並追加 v4。因此引擎使用 `%APPDATA%\ChewingDev\chewing.dat\v4\user_dict.csv`，選單及設定入口卻用 `%APPDATA%\ChewingDev\v4\user_dict.csv`。兩者確實不一致；不能藉由選單檔案判斷引擎完全沒寫入。
6. libchewing flush() 開檔、寫入或 rename 失敗只寫日誌並返回；process_keyevent 仍清除 dirty 狀態，先前的加入通知保留。若舊 chewing.dat 是檔案，建資料夾失敗也可能退回記憶體詞庫。這主要能解釋重建 editor 後遺失；尚未查使用者實際環境，不宣稱已發生。
7. 工程／共用候選選取會送出並清空 native composition；目前未找到畫面換詞但 native 保留舊詞導致 Ctrl 誤存的路徑。加詞方向預設為游標之前 N 個字，成功提示顯示實際加入的片段。

## 程式位置

- windows-chewing-tsf：tip/src/text_service/chewing.rs（on_test_keydown、handle_shared_candidate_key、ID_HASHED、build_editor_from_cfg）、crates/chewing_tip_core/src/shell.rs（isolated_editor）、crates/chewing_tip_core/src/config.rs（預設設定）。
- libchewing：src/editor/mod.rs（Entering／Selecting、learn_phrase_in_range_notify、flush、process_keyevent）、src/editor/selection/phrase.rs（候選範圍）、src/path.rs（user_versioned_path）、src/user/dict.rs、src/dictionary/composite.rs（記憶體與候選共用）。

## 後續最小驗證與修正範圍

以合成詞庫驗證 Ctrl＋2／3／4／5，涵蓋一般組字、原生候選及混合候選狀態。新增後先在同一 editor、完整讀音、相同詞長範圍及所有候選頁查找，再重新建立 editor 比較；另外模擬不可建立目錄、不可替換檔案。

若修正：統一引擎及編輯器路徑，先備份並按「詞＋讀音」合併既有兩處內容，確認重讀成功後再切換；不得直接搬走或覆蓋私人詞庫。將存檔結果與畫面通知連動，失敗時保留待儲存狀態。候選中加詞需保留原組字及游標，不能靠提交整串來避開狀態。

這些工作需在獨立修正分支驗證，不納入本次只更新正式版資訊的 1.3.2。
