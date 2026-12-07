#!/usr/bin/env python3
"""Dedicated GTK editor for explicit single-letter candidate drafts."""
import copy
from pathlib import Path
from gi.repository import Gtk, Pango
import letter_variants as variants
import settings_store as store


class LetterVariantsPage:
    def __init__(self, parent, label, button):
        self.parent, self.label, self.button = parent, label, button
        self.document = None
        self.initial = None
        self.revision = None
        self.load_error = None
        self.can_replace = True
        self.refreshing = False
        self.page_index = parent.notebook.get_n_pages()
        box = parent.page('字母候選')
        box.pack_start(label('注音模式按 Shift＋字母開始英文組字（例：A → a／Å／α；L → l／Λ／λ）。直接英文模式不使用此表。'), False, False, 0)
        box.pack_start(label('原輸入固定第一候選；重複項目會略過。此頁請按「儲存字母候選」，不由下方「套用」儲存。'), False, False, 0)
        self.enabled = Gtk.CheckButton(label='啟用單字母候選')
        self.enabled.connect('toggled', self.toggle)
        mode_actions = Gtk.Box(spacing=8)
        mode_actions.pack_start(self.enabled, False, False, 0)
        self.save_button = button('儲存字母候選', lambda: parent.guard(self.save))
        mode_actions.pack_end(self.save_button, False, False, 0)
        box.pack_start(mode_actions, False, False, 0)
        choose = Gtk.Box(spacing=10)
        choose.pack_start(label('選擇字母'), False, False, 0)
        self.selector = Gtk.ComboBoxText()
        for letter in variants.LETTERS:
            self.selector.append(letter, letter.upper())
        self.selector.set_active_id('a')
        self.selector.connect('changed', lambda *_: self.refresh_rows())
        choose.pack_start(self.selector, False, False, 0)
        self.count = label('')
        choose.pack_start(self.count, False, False, 0)
        box.pack_start(choose, False, False, 0)
        self.model = Gtk.ListStore(int, str, str, str)
        self.tree = Gtk.TreeView(model=self.model)
        for index, caption in ((1, '順序'), (2, '候選文字'), (3, 'Unicode 名稱／碼點')):
            renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
            column = Gtk.TreeViewColumn(caption, renderer, text=index)
            column.set_expand(index == 3)
            column.set_min_width(75 if index == 1 else 150 if index == 2 else 300)
            if index == 3:
                column.set_max_width(460)
            self.tree.append_column(column)
        self.tree.set_tooltip_column(3)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        scroll.set_overlay_scrolling(False)
        scroll.set_min_content_height(150)
        scroll.add(self.tree)
        box.pack_start(scroll, True, True, 0)
        self.editor_buttons = []
        edit_actions = Gtk.Box(spacing=6)
        for title, callback in [('新增', self.add), ('編輯', self.edit), ('移除', self.remove),
                                ('上移', lambda: self.move(-1)), ('下移', lambda: self.move(1))]:
            item = button(title, lambda action=callback: parent.guard(action))
            self.editor_buttons.append(item)
            edit_actions.pack_start(item, False, False, 0)
        box.pack_start(edit_actions, False, False, 0)
        reset_actions = Gtk.Box(spacing=6)
        self.reset_letter_button = button('還原此字母預設', lambda: parent.guard(self.reset_letter))
        reset_actions.pack_start(self.reset_letter_button, False, False, 0)
        reset_actions.pack_start(button('全部還原／建立預設草稿', lambda: parent.guard(self.reset_all)), False, False, 0)
        reset_actions.pack_start(button('重新讀取檔案', lambda: parent.guard(self.reload)), False, False, 0)
        reset_actions.pack_start(button('匯入 JSON／預覽', lambda: parent.guard(self.import_file)), False, False, 0)
        self.export_button = button('匯出 JSON／預覽', lambda: parent.guard(self.export_file))
        reset_actions.pack_start(self.export_button, False, False, 0)
        box.pack_start(reset_actions, False, False, 0)
        self.info = label('')
        box.pack_start(self.info, False, False, 0)
        self.load()

    def dirty(self):
        return self.document is not None and self.document != self.initial

    def require_document(self):
        if self.document is None:
            raise ValueError('請先處理頁面中的讀取錯誤，或明確建立預設草稿／匯入 JSON。')

    def require_replacement(self):
        if not self.can_replace:
            raise ValueError('原檔目前無法安全讀寫；請先處理檔案或符號連結，再重新讀取。')

    def letter(self):
        return self.selector.get_active_id() or 'a'

    def toggle(self, *_):
        if not self.refreshing and self.document is not None:
            self.document['enabled'] = self.enabled.get_active()
            self.info.set_text('字母候選有未儲存的變更，請按「儲存字母候選」。')

    def load(self):
        snapshot = variants.load_snapshot()
        self.document = snapshot.document
        self.initial = copy.deepcopy(snapshot.document)
        self.revision = snapshot.revision
        self.load_error = snapshot.error
        self.can_replace = snapshot.can_replace
        self.refreshing = True
        self.enabled.set_active(bool(self.document and self.document['enabled']))
        self.refreshing = False
        self.refresh_rows()
        if snapshot.error:
            self.info.set_text(snapshot.error + '\n檔案：' + str(variants.config_path()) +
                ('\n可匯入有效 JSON 或建立預設草稿，確認並儲存後會備份原檔。' if snapshot.can_replace else
                 '\n先處理此路徑，再按「重新讀取檔案」；不會覆寫原檔。'))
        else:
            self.info.set_text('目前使用內建預設，尚未建立個人設定檔。' if snapshot.source == 'default' else '已讀取字母候選。')

    def reload(self):
        if self.dirty() and not self.confirm('放棄尚未儲存的字母候選變更，重新讀取檔案？'):
            return
        self.load()

    def refresh_rows(self, selected=None):
        self.model.clear()
        editable = self.document is not None
        self.enabled.set_sensitive(editable)
        for item in self.editor_buttons:
            item.set_sensitive(editable)
        self.reset_letter_button.set_sensitive(editable)
        self.export_button.set_sensitive(editable)
        self.save_button.set_sensitive(editable and self.can_replace)
        letter = self.letter()
        self.model.append([-1, '0（固定）', '原輸入 ' + letter.upper() + '／' + letter, '依實際輸入大小寫'])
        values = self.document['letters'][letter] if editable else []
        for index, value in enumerate(values):
            self.model.append([index, str(index + 1), value, variants.candidate_description(value)])
        self.count.set_text(f'可編輯候選 {len(values)}／64 筆；另保留原輸入')
        if selected is not None and 0 <= selected < len(values):
            self.tree.get_selection().select_path(selected + 1)

    def selected_index(self):
        model, selected = self.tree.get_selection().get_selected()
        if selected is None:
            raise ValueError('請先選擇一筆可編輯候選。')
        index = model[selected][0]
        if index < 0:
            raise ValueError('原輸入固定為第一候選，不能編輯、移除或移動。')
        return index

    def change(self, values, selected=None):
        self.require_document()
        self.document = variants.replace_candidates(self.document, self.letter(), values)
        self.refresh_rows(selected)
        self.info.set_text('字母候選有未儲存的變更，請按「儲存字母候選」。')

    def candidate_dialog(self, value=''):
        dialog = Gtk.Dialog(title='字母 ' + self.letter().upper() + ' 的候選', transient_for=self.parent, modal=True)
        dialog.set_default_size(440, 160)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認草稿', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.pack_start(self.label('輸入 1–8 個字元，不可含空白、控制或零寬格式字元；候選最多 64 筆。'), False, False, 8)
        entry = Gtk.Entry(text=value)
        box.pack_start(entry, False, False, 8)
        dialog.candidate_entry = entry
        dialog.show_all()
        response = dialog.run()
        result = entry.get_text()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return None
        return variants.validate_candidate(result)

    def add(self):
        self.require_document()
        values = self.document['letters'][self.letter()]
        if len(values) >= variants.MAX_CANDIDATES:
            raise ValueError('此字母已有 64 筆候選，請先移除一筆。')
        value = self.candidate_dialog()
        if value is not None:
            self.change(values + [value], len(values))

    def edit(self):
        self.require_document()
        index = self.selected_index()
        values = list(self.document['letters'][self.letter()])
        value = self.candidate_dialog(values[index])
        if value is not None:
            values[index] = value
            self.change(values, index)

    def remove(self):
        self.require_document()
        index = self.selected_index()
        values = list(self.document['letters'][self.letter()])
        values.pop(index)
        self.change(values, min(index, len(values) - 1))

    def move(self, delta):
        self.require_document()
        index = self.selected_index()
        values = list(self.document['letters'][self.letter()])
        target = index + delta
        if not 0 <= target < len(values):
            return
        values[index], values[target] = values[target], values[index]
        self.change(values, target)

    def confirm(self, text):
        dialog = Gtk.MessageDialog(transient_for=self.parent, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL, text=text)
        response = dialog.run()
        dialog.destroy()
        return response == Gtk.ResponseType.OK

    def reset_letter(self):
        self.require_document()
        letter = self.letter()
        if self.confirm('將 ' + letter.upper() + ' 的候選還原為內建預設？仍須按「儲存字母候選」。'):
            self.change(variants.load_defaults()['letters'][letter])

    def reset_all(self):
        self.require_replacement()
        if self.confirm('以內建預設重建 A–Z 全部候選與啟用狀態？原檔在按「儲存字母候選」前不變；儲存時保留原檔備份。'):
            self.stage(variants.load_defaults())

    def stage(self, document):
        self.require_replacement()
        variants.encode(document)
        self.document = copy.deepcopy(document)
        self.refreshing = True
        self.enabled.set_active(self.document['enabled'])
        self.refreshing = False
        self.refresh_rows()
        self.info.set_text('已建立字母候選草稿；尚未改動原檔，請按「儲存字母候選」。')

    def confirm_preview(self, document, export=False):
        dialog = Gtk.Dialog(title='匯出字母候選預覽' if export else '匯入字母候選預覽', transient_for=self.parent, modal=True)
        dialog.set_default_size(680, 500)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '下一步：選擇匯出位置' if export else '確認匯入草稿', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        total = sum(len(values) for values in document['letters'].values())
        state = '啟用' if document['enabled'] else '停用'
        text = f'A–Z 共 26 組、{total} 筆可編輯候選；{state}。原輸入仍固定為第一候選。'
        text += ' 匯出目前草稿，不會修改輸入法設定。' if export else ' 將取代目前字母候選草稿，仍須另按「儲存字母候選」才會寫檔。'
        box.pack_start(self.label(text), False, False, 10)
        model = Gtk.ListStore(str, str, str, str)
        for letter in variants.LETTERS:
            values = document['letters'][letter]
            for index, value in enumerate(values):
                model.append([letter.upper(), str(index + 1), value, variants.candidate_description(value)])
            if not values:
                model.append([letter.upper(), '0', '只有原輸入', ''])
        tree = Gtk.TreeView(model=model)
        for index, caption in enumerate(('字母', '順序', '候選', 'Unicode 名稱／碼點')):
            renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
            column = Gtk.TreeViewColumn(caption, renderer, text=index)
            if index == 3:
                column.set_max_width(420)
                column.set_expand(True)
            tree.append_column(column)
        tree.set_tooltip_column(3)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        scroll.add(tree)
        box.pack_start(scroll, True, True, 8)
        dialog.preview_model = model
        dialog.preview_document = document
        dialog.show_all()
        result = dialog.run()
        dialog.destroy()
        return result == Gtk.ResponseType.OK

    def import_file(self):
        self.require_replacement()
        path = self.parent.choose_file('匯入字母候選 JSON')
        if not path:
            return
        document = variants.decode(store.read_bytes(Path(path)))
        if self.confirm_preview(document):
            self.stage(document)

    def export_file(self):
        self.require_document()
        document = copy.deepcopy(self.document)
        if not self.confirm_preview(document, export=True):
            return
        path = self.parent.choose_file('匯出字母候選 JSON', save=True)
        if path:
            store.export_bytes(Path(path), variants.encode(document))
            self.info.set_text('已匯出目前字母候選草稿；未改動輸入法設定。')

    def save(self):
        self.require_document()
        self.require_replacement()
        revision, _ = variants.save_document(self.document, self.revision)
        self.revision = revision
        self.initial = copy.deepcopy(self.document)
        self.load_error = None
        self.info.set_text('字母候選已儲存。')
        try:
            self.parent.backend.reload()
        except Exception as error:
            self.info.set_text('字母候選已儲存，但無法通知輸入法重新載入；可稍後再按儲存重試。')
            raise ValueError('字母候選已儲存，但尚未載入輸入法：' + str(error)) from error
        self.info.set_text('字母候選已儲存並通知輸入法重新載入。')
