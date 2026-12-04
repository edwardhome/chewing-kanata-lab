#!/usr/bin/env python3
"""User-maintained engine shortcuts, separate from Fcitx global shortcuts."""
import copy
from gi.repository import Gtk
import keybindings
import settings_store

ACTIONS = {'text': '輸入指定文字', 'toggle_simplified_chinese': '切換繁體／簡體',
           'toggle_hsu_keyboard': '切換標準／許氏鍵盤', 'selecting_unlearn_phrase': '忘記目前選取的學習詞'}

class KeybindingsPage:
    def __init__(self, parent, label, button):
        self.parent = parent
        self.label, self.button = label, button
        self.path = settings_store.config_dir() / 'keybindings.json'
        self.document = keybindings.load_document(self.path)
        self.initial = copy.deepcopy(self.document)
        self.revision = settings_store.revision(settings_store.read_bytes(self.path))
        box = parent.page('自訂快捷鍵')
        box.pack_start(label('只在 AI新酷音作用時使用。輸入文字快捷鍵會先送出已完成的組字，再輸入指定文字；尚有未完成注音時不觸發；忘詞只作用於能精確確認讀音範圍的原生候選。'), False, False, 0)
        self.model = Gtk.ListStore(str, str, str, str)
        self.tree = Gtk.TreeView(model=self.model)
        for i, title in enumerate(['按鍵', '動作', '參數', '動作識別碼']):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            column.set_visible(i != 3)
            self.tree.append_column(column)
        box.pack_start(self.tree, True, True, 0)
        self.refresh()
        actions = Gtk.Box(spacing=8)
        for title, callback in [('新增', self.edit), ('編輯', lambda: self.edit(True)), ('移除', self.remove)]:
            actions.pack_start(button(title, lambda cb=callback: parent.guard(cb)), False, False, 0)
        box.pack_start(actions, False, False, 0)
        box.pack_start(label('例如 Ctrl+F12、Ctrl+Delete。修改後按主視窗「套用」。英文鍵盤布局在「打字與鍵盤」選擇。'), False, False, 0)

    def refresh(self):
        self.model.clear()
        for binding in self.document['bindings']:
            self.model.append([binding['key'], ACTIONS[binding['action']], binding.get('param', ''), binding['action']])

    def edit(self, selected=False):
        old_key = None
        value = {'key': '', 'action': 'text', 'param': ''}
        if selected:
            model, item = self.tree.get_selection().get_selected()
            if item is None: return
            old_key = model[item][0]
            value = next(b for b in self.document['bindings'] if b['key'] == old_key)
        dialog = Gtk.Dialog(title='自訂快捷鍵', transient_for=self.parent, modal=True)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認', Gtk.ResponseType.OK)
        key = Gtk.Entry(text=value['key'])
        action = Gtk.ComboBoxText()
        for name, description in ACTIONS.items(): action.append(name, description)
        action.set_active_id(value['action'])
        param = Gtk.Entry(text=value.get('param',''))
        for title, widget in [('按鍵組合', key), ('動作', action), ('要輸入的文字（僅輸入文字動作使用）', param)]:
            dialog.get_content_area().pack_start(self.label(title), False, False, 5)
            dialog.get_content_area().pack_start(widget, False, False, 5)
        dialog.show_all()
        answer = dialog.run()
        result = {'key':key.get_text(), 'action':action.get_active_id(), 'param':param.get_text()}
        dialog.destroy()
        if answer != Gtk.ResponseType.OK: return
        if result['action'] != 'text': result['param'] = ''
        proposed = copy.deepcopy(self.document)
        proposed['bindings'] = [b for b in proposed['bindings'] if b['key'] != old_key]
        proposed['bindings'].append(result)
        keybindings.validate_document(proposed)
        self.document = proposed
        self.refresh()

    def remove(self):
        model, item = self.tree.get_selection().get_selected()
        if item is not None:
            key = model[item][0]
            self.document['bindings'] = [b for b in self.document['bindings'] if b['key'] != key]
            self.refresh()

    def validate(self):
        keybindings.validate_document(self.document)
        if settings_store.revision(settings_store.read_bytes(self.path)) != self.revision:
            raise ValueError('快捷鍵已被其他視窗修改，請重新開啟設定')

    def pending_change(self):
        self.validate()
        if self.document != self.initial:
            return (self.path, self.document, self.revision)
        return None

    def accepted(self):
        self.revision = settings_store.revision(settings_store.read_bytes(self.path))
        self.initial = copy.deepcopy(self.document)
