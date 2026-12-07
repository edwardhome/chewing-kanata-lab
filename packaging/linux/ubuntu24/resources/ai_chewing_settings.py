#!/usr/bin/env python3
"""Native GTK preferences for AI Chewing; changes require explicit Apply."""
import copy
import json
import os
import threading
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib, Gtk, GObject
import settings_store as store
import app_rules
import engineering_exchange as engineering

RESOURCES = Path(__file__).resolve().parent
CONFIG_URI = 'fcitx://config/addon/ai-chewing'
LABELS = {
 'DefaultEnglish':'預設以英文模式啟動', 'DefaultFullSpace':'預設以全形模式啟動',
 'EscCleanAllBuf':'使用 Esc 清空組字', 'EnableAutoLearn':'自動學習常用詞與新詞',
 'EnableFullwidthToggleKey':'Shift＋Space 切換全半形', 'FullShapeSymbols':'Shift 輸入全形標點',
 'EnableCapsLock':'使用 Caps Lock 控制中英文', 'LockChineseOnCapsLock':'Caps Lock 開啟時使用中文',
 'ShowNotification':'顯示中／英切換提示', 'CursorCandidateList':'方向鍵選取候選',
 'SortCandidatesByFrequency':'依常用程度排序候選', 'ShiftKeySensitivity':'單次 Shift 按壓上限（毫秒）',
 'ConversionEngine':'選詞模式', 'InitialLetterHoldDelayMs':'首字母長按轉小寫（毫秒）',
 'SimulateEnglishLayout':'模擬英文鍵盤布局', 'SelectionKey':'選字鍵', 'PageSize':'每頁候選數',
 'CandidateLayout':'候選排列', 'UseKeypadAsSelection':'使用數字鍵盤選字',
 'AddPhraseForward':'Ctrl＋數字儲存游標前方的詞', 'ChoiceBackward':'向後選詞',
 'AutoShiftCursor':'選字後移至下一字', 'EasySymbolInput':'啟用簡易符號輸入',
 'SpaceAsSelection':'空白鍵叫出選字視窗',
 'Layout': '注音鍵盤配置', 'FHoldDelayMs': 'F 長按延遲（毫秒）',
 'EnableDoubleShift': '雙擊 Shift 切換中英文', 'DoubleShiftIntervalMs': '雙 Shift 間隔（毫秒）',
 'EnableShiftLetterEnglish': 'Shift＋字母開始英文組字', 'EnableEngineeringLexicon': '啟用英文與工程候選',
 'EnableCommonEnglish': '啟用 50,000 筆常用英文補全', 'EnableAppInputRules': '啟用 APP 預設輸入模式',
 'EnableOllama': '啟用本機 Ollama（選用）', 'OllamaModel': 'Ollama 模型', 'OllamaPort': 'Ollama 連接埠',
}


def unpack(value):
    if isinstance(value, GLib.Variant):
        return unpack(value.unpack())
    if isinstance(value, dict):
        return {k: unpack(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [unpack(v) for v in value]
    return value


class Fcitx:
    def __init__(self):
        self.proxy = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START,
            None, 'org.fcitx.Fcitx5', '/controller', 'org.fcitx.Fcitx.Controller1', None)
        if not self.proxy.get_name_owner():
            raise ValueError('Fcitx5 尚未執行，請先登入桌面並啟用 AI新酷音')

    def call(self, method, args=None):
        return unpack(self.proxy.call_sync(method, args, Gio.DBusCallFlags.NONE, 5000, None))

    def capabilities(self):
        import runtime_capabilities
        root = Path(os.environ.get('XDG_CACHE_HOME', str(Path.home() / '.cache'))) / 'ai-chewing/capabilities'
        root.mkdir(parents=True, exist_ok=True)
        return runtime_capabilities.probe(root)

    def get(self):
        return self.call('GetConfig', GLib.Variant('(s)', (CONFIG_URI,)))

    def set(self, values):
        payload = {k: GLib.Variant('s', str(v)) for k, v in values.items()}
        self.call('SetConfig', GLib.Variant('(sv)', (CONFIG_URI, GLib.Variant('a{sv}', payload))))

    def reload(self):
        self.call('ReloadAddonConfig', GLib.Variant('(s)', ('ai-chewing',)))

    def configure(self, addon):
        self.call('ConfigureAddon', GLib.Variant('(s)', (addon,)))


def label(text):
    item = Gtk.Label(label=text, xalign=0)
    item.set_line_wrap(True)
    item.set_selectable(True)
    return item


def button(text, action):
    item = Gtk.Button(label=text)
    item.connect('clicked', lambda *_: action())
    return item


class Preferences(Gtk.Window):
    def __init__(self, backend=None):
        super().__init__(title='AI新酷音設定')
        self.set_default_size(920, 620)
        self.closed = False
        self.connect('destroy', lambda *_: setattr(self, 'closed', True))
        self.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
        self.connect('delete-event', lambda *_: not self.confirm_discard() if self.dirty() else False)
        self.backend = backend or Fcitx()
        self.values, self.schemas = self.backend.get()
        self.initial_values = dict(self.values)
        self.fields = {}
        self.widgets = {}
        self.capabilities = self.backend.capabilities() if hasattr(self.backend, 'capabilities') else {'options': {}, 'layouts': {}}
        self.defaults = json.loads((RESOURCES / 'f-layer-defaults.json').read_text())
        self.mappings, self.mapping_revision = store.load_json(store.config_dir() / 'f-layer.json', {})
        store.validate_mappings(self.mappings, self.defaults)
        self.initial_mappings = dict(self.mappings)
        self.rules = app_rules.load_document()
        self.rule_revision = store.revision(store.read_bytes(app_rules.config_path()))
        self.initial_rules = copy.deepcopy(self.rules)
        self.outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=12)
        self.add(self.outer)
        self.notebook = Gtk.Notebook(scrollable=True)
        self.outer.pack_start(self.notebook, True, True, 0)
        self.add_native_page()
        self.add_f_page()
        self.add_apps_page()
        from keybindings_ui import KeybindingsPage
        self.keybindings_page = KeybindingsPage(self, label, button)
        self.add_engineering_page()
        from managed_lexicon_ui import ManagedLexiconPage
        self.managed_page = ManagedLexiconPage(self, label, button)
        self.add_desktop_page()
        self.add_other_page()
        from letter_variants_ui import LetterVariantsPage
        self.letter_variants_page = LetterVariantsPage(self, label, button)
        self.status = label('變更後請按「套用」。私人詞庫不會因切換注音鍵盤而移除。')
        self.outer.pack_start(self.status, False, False, 0)
        actions = Gtk.Box(spacing=8)
        actions.pack_start(button('匯出設定', lambda: self.guard(self.export_settings)), False, False, 0)
        actions.pack_start(button('匯入設定', lambda: self.guard(self.import_settings)), False, False, 0)
        actions.pack_end(button('套用', lambda: self.guard(self.apply)), False, False, 0)
        actions.pack_end(button('關閉', self.close), False, False, 0)
        self.outer.pack_start(actions, False, False, 0)

    def dirty(self):
        native = any(getter() != str(self.initial_values.get(key, '')) for key, (getter, _) in self.fields.items())
        engineering = getattr(self, 'engineering_loaded', False) and self.engineering_document != self.initial_engineering
        shortcuts = hasattr(self, 'keybindings_page') and self.keybindings_page.document != self.keybindings_page.initial
        letters = hasattr(self, 'letter_variants_page') and self.letter_variants_page.dirty()
        return native or self.mappings != self.initial_mappings or self.rules != self.initial_rules or engineering or shortcuts or self.simplified_dirty() or letters

    def confirm_discard(self):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL, text='有尚未儲存的變更，確定要放棄？')
        result = dialog.run()
        dialog.destroy()
        return result == Gtk.ResponseType.OK

    def guard(self, action):
        try:
            action()
        except Exception as error:
            self.status.set_text(str(error))
            dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK, text='無法完成操作')
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

    def page(self, title):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=14)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        scroll.set_overlay_scrolling(False)
        scroll.add(box)
        self.notebook.append_page(scroll, Gtk.Label(label=title))
        return box

    def add_native_page(self):
        box = self.page('打字與鍵盤')
        box.pack_start(label('一般注音請選「標準注音（大千）」。倚天、許氏等配置的鍵位不同。'), False, False, 0)
        box.pack_start(button('選擇標準注音（按套用後生效）', lambda: self.fields['Layout'][1]('Default Keyboard')), False, False, 0)
        grid = Gtk.Grid(column_spacing=20, row_spacing=10)
        box.pack_start(grid, False, False, 0)
        row = 0
        for _, options in self.schemas:
            for key, kind, description, default, annotation in options:
                value = self.values.get(key, default)
                name = LABELS.get(key, description)
                enum_overrides = {'ConversionEngine': {'0':'簡單注音','1':'智慧選詞','2':'模糊智慧選詞'}, 'SimulateEnglishLayout': {'0':'無','1':'Dvorak','2':'Carpalx (QGMLWY)','3':'Colemak','4':'Colemak-DH ANSI','5':'Colemak-DH Orth','6':'Workman'}}
                if key in enum_overrides:
                    kind = 'Enum'
                    annotation = {'Enum': {k:k for k in enum_overrides[key]}, 'EnumI18n': enum_overrides[key]}
                if kind == 'Boolean':
                    widget = Gtk.CheckButton(label=name)
                    widget.set_active(str(value).lower() == 'true')
                    getter = lambda w=widget: 'True' if w.get_active() else 'False'
                    setter = lambda v, w=widget: w.set_active(str(v).lower() == 'true')
                    grid.attach(widget, 0, row, 2, 1)
                else:
                    grid.attach(label(name), 0, row, 1, 1)
                    if kind == 'Enum':
                        widget = Gtk.ComboBoxText()
                        names = annotation.get('EnumI18n', {})
                        for index, option in annotation.get('Enum', {}).items():
                            if key == 'Layout' and not self.capabilities['layouts'].get(option, True):
                                continue
                            shown = names.get(index, option)
                            if key == 'Layout' and option == 'Default Keyboard':
                                shown = '標準注音（大千）'
                            widget.append(option, shown)
                        widget.set_active_id(str(value))
                        getter = lambda w=widget: w.get_active_id()
                        setter = lambda v, w=widget: w.set_active_id(str(v))
                    elif kind == 'Integer':
                        widget = Gtk.SpinButton.new_with_range(float(annotation.get('IntMin', 0)),
                            float(annotation.get('IntMax', 65535)), 1)
                        widget.set_value(float(value))
                        getter = lambda w=widget: str(w.get_value_as_int())
                        setter = lambda v, w=widget: w.set_value(float(v))
                    elif kind == 'String':
                        widget = Gtk.Entry(text=str(value))
                        getter = lambda w=widget: w.get_text()
                        setter = lambda v, w=widget: w.set_text(str(v))
                    else:
                        continue
                    widget.set_hexpand(True)
                    grid.attach(widget, 1, row, 1, 1)
                if not self.capabilities['options'].get(key, True):
                    widget.set_sensitive(False)
                    widget.set_tooltip_text('此系統的 libchewing 版本不支援這個選項')
                self.widgets[key] = widget
                self.fields[key] = (getter, setter)
                row += 1
        if 'EnableCapsLock' in self.widgets:
            caps = self.widgets['EnableCapsLock']
            def sensitivity(*_):
                for key in ('EnableDoubleShift', 'DefaultEnglish', 'EnableAppInputRules'):
                    if key in self.widgets:
                        self.widgets[key].set_sensitive(not caps.get_active())
            caps.connect('toggled', sensitivity)
            sensitivity()

    def add_f_page(self):
        box = self.page('F 分層鍵盤')
        box.pack_start(label('點選按鍵修改 F 層輸出。每鍵一個字元；留空保留原按鍵功能。F、退格與修飾鍵保留用途。'), False, False, 0)
        self.key_buttons = {}
        rows = [[27], [192,49,50,51,52,53,54,55,56,57,48,189,187],
                [81,87,69,82,84,89,85,73,79,80,219,221,220],
                [65,83,68,70,71,72,74,75,76,186,222],
                [90,88,67,86,66,78,77,188,190,191], [32]]
        self.default_by_key = {str(r['key']): r for r in self.defaults}
        for keys in rows:
            row = Gtk.Box(spacing=4)
            for key in keys:
                key = str(key)
                item = button('', lambda k=key: self.edit_key(k))
                item.set_size_request(54 if key != '32' else 280, 58)
                if key not in self.default_by_key:
                    item.set_label('F\n分層')
                    item.set_sensitive(False)
                else:
                    self.key_buttons[key] = item
                row.pack_start(item, False, False, 0)
            box.pack_start(row, False, False, 0)
        self.refresh_keys()
        box.pack_start(button('全部還原預設值（按套用後儲存）', self.reset_f), False, False, 0)
        box.pack_start(label('長按延遲在「打字與鍵盤」設定。標準注音的無衝突映射可提前啟用；U、M、英文模式與其他注音配置仍等待長按門檻。'), False, False, 0)

    def refresh_keys(self):
        for key, item in self.key_buttons.items():
            row = self.default_by_key[key]
            item.set_label(row['label'] + '\n' + (self.mappings.get(key, row['output']) or '原鍵'))

    def reset_f(self):
        self.mappings = {}
        self.refresh_keys()

    def edit_key(self, key):
        row = self.default_by_key[key]
        dialog = Gtk.Dialog(title='F + ' + row['label'], transient_for=self, modal=True)
        dialog.add_button('取消', Gtk.ResponseType.CANCEL)
        dialog.add_button('還原此鍵', 1)
        dialog.add_button('確認', Gtk.ResponseType.OK)
        entry = Gtk.Entry(text=self.mappings.get(key, row['output']))
        dialog.get_content_area().pack_start(label('一個字元；留空使用原按鍵'), False, False, 8)
        dialog.get_content_area().pack_start(entry, False, False, 8)
        dialog.show_all()
        answer = dialog.run()
        value = entry.get_text()
        dialog.destroy()
        if answer == 1:
            self.mappings.pop(key, None)
        elif answer == Gtk.ResponseType.OK:
            proposed = dict(self.mappings, **{key: value})
            try:
                store.validate_mappings(proposed, self.defaults)
            except ValueError as error:
                self.status.set_text(str(error))
                return
            self.mappings = proposed
        self.refresh_keys()

    def add_apps_page(self):
        box = self.page('應用程式')
        box.pack_start(label('終端機與檔案總管預設英文。這是新酷音內部英文，保留 F 分層。手動切換在同次 APP 造訪中保留；離開再返回才套用預設。'), False, False, 0)
        self.app_rules_toggle = Gtk.CheckButton(label='啟用 APP 預設輸入模式')
        native_toggle = self.widgets.get('EnableAppInputRules')
        if native_toggle is not None:
            self.app_rules_bindings = [
                native_toggle.bind_property('active', self.app_rules_toggle, 'active',
                    GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE),
                native_toggle.bind_property('sensitive', self.app_rules_toggle, 'sensitive',
                    GObject.BindingFlags.SYNC_CREATE),
            ]
        else:
            self.app_rules_toggle.set_sensitive(False)
        box.pack_start(self.app_rules_toggle, False, False, 0)
        box.pack_start(label('同一 APP 的桌面／執行檔識別碼會一起編輯與移除。變更後按下方「套用」，再切到其他 APP 並返回；Caps Lock 控制模式啟用時優先。'), False, False, 0)
        self.applications = [app for app in app_rules.list_applications() if app.get('desktop_file')]
        self.app_model = Gtk.ListStore(str, str, str, str)
        tree = Gtk.TreeView(model=self.app_model)
        for i, title in ((0, 'APP 名稱'), (3, '程式識別碼'), (2, '預設模式')):
            tree.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i))
        box.pack_start(tree, True, True, 0)
        self.app_tree = tree
        actions = Gtk.Box(spacing=8)
        quick = Gtk.Box(spacing=8)
        quick.pack_start(button('新增終端機規則', lambda: self.guard(lambda: self.add_app(category='terminal'))), False, False, 0)
        quick.pack_start(button('新增檔案總管規則', lambda: self.guard(lambda: self.add_app(category='files'))), False, False, 0)
        box.pack_start(quick, False, False, 0)
        actions.pack_start(button('從 APP 清單新增', lambda: self.guard(self.add_app)), False, False, 0)
        actions.pack_start(button('編輯選取項目', lambda: self.guard(self.edit_app)), False, False, 0)
        actions.pack_start(button('移除選取項目', self.remove_app), False, False, 0)
        box.pack_start(actions, False, False, 0)
        self.refresh_apps()

    def refresh_apps(self):
        self.app_model.clear()
        self.app_groups = app_rules.grouped_rules(self.rules, self.applications)
        for rule in self.app_groups:
            mode = '模式不一致（請編輯）' if rule['mixed'] else ('英文' if rule['mode'] == 'english' else '注音')
            self.app_model.append([rule['display_name'], rule['app_id'], mode, '、'.join(rule['configured_ids'])])

    def add_app(self, existing=None, category=None):
        title = {'terminal': '終端機預設模式', 'files': '檔案總管預設模式'}.get(category, 'APP 預設模式')
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dialog.set_default_size(700, 540)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(6)
        box.set_margin_start(12)
        box.set_margin_end(12)
        self.applications = [app for app in app_rules.list_applications() if app.get('desktop_file')]
        search = Gtk.SearchEntry()
        search.set_placeholder_text('搜尋 APP 名稱、識別碼、終端機或檔案總管')
        box.pack_start(search, False, False, 0)
        model = Gtk.ListStore(str, str, str, str)
        for app in self.applications:
            kind = app_rules.application_category(app)
            kind_name = {'terminal': '終端機', 'files': '檔案總管', 'other': ''}[kind]
            shown = app['display_name'] + ('（' + kind_name + '）' if kind_name else '')
            model.append([app['app_id'], shown, '執行中' if app['running'] else '',
                          app_rules.application_search_text(app)])
        visible = model.filter_new()
        def matches(model, tree_iter, _):
            query = search.get_text().strip().casefold()
            app_id = model[tree_iter][0]
            app = next(app for app in self.applications if app['app_id'] == app_id)
            return (category is None or app_rules.application_category(app) == category) and all(
                term in model[tree_iter][3] for term in query.split())
        visible.set_visible_func(matches)
        search.connect('search-changed', lambda *_: visible.refilter())
        # 'changed' also makes programmatic/quick entry immediately searchable.
        search.connect('changed', lambda *_: visible.refilter())
        tree = Gtk.TreeView(model=visible)
        for column, caption in ((1, 'APP 名稱'), (0, '程式識別碼'), (2, '狀態')):
            tree.append_column(Gtk.TreeViewColumn(caption, Gtk.CellRendererText(), text=column))
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        scroll.set_overlay_scrolling(False)
        scroll.set_min_content_height(150)
        scroll.add(tree)
        box.pack_start(scroll, True, True, 0)
        box.pack_start(label('選取上方 APP，或自行輸入 Fcitx 回報的程式識別碼。同一 APP 的識別碼會一起更新；確認後仍須按主視窗「套用」。'), False, False, 0)
        app_id_entry = Gtk.Entry(text=existing['app_id'] if existing else '')
        name = Gtk.Entry(text=existing['display_name'] if existing else '')
        mode = Gtk.ComboBoxText()
        mode.append('english', '英文（保留 F 分層）')
        mode.append('bopomofo', '注音')
        mode.set_active_id(existing['mode'] if existing else 'english')
        grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        for row, (caption, widget) in enumerate((('程式識別碼', app_id_entry), ('顯示名稱', name), ('預設輸入模式', mode))):
            widget.set_hexpand(True)
            grid.attach(label(caption), 0, row, 1, 1)
            grid.attach(widget, 1, row, 1, 1)
        box.pack_start(grid, False, False, 0)
        def selected(selection):
            chosen_model, chosen = selection.get_selected()
            if chosen is not None:
                app = next(app for app in self.applications if app['app_id'] == chosen_model[chosen][0])
                app_id_entry.set_text(app['app_id'])
                name.set_text(app['display_name'])
        tree.get_selection().connect('changed', selected)
        if existing is None and category is not None and len(visible):
            tree.get_selection().select_path(0)
        dialog.application_search = search
        dialog.application_tree = tree
        dialog.application_filter = visible
        dialog.app_id_entry = app_id_entry
        dialog.mode_combo = mode
        dialog.show_all()
        response = dialog.run()
        app_id, shown, target_mode = app_id_entry.get_text(), name.get_text(), mode.get_active_id()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        app_id = app_rules.normalize_app_id(app_id)
        self.rules = app_rules.update_application(
            self.rules, app_id, target_mode, shown,
            previous_id=existing['app_id'] if existing else None,
            applications=self.applications)
        self.refresh_apps()

    def edit_app(self):
        model, selected = self.app_tree.get_selection().get_selected()
        if selected is not None:
            app_id = model[selected][1]
            self.add_app(next(r for r in self.app_groups if r['app_id'] == app_id))

    def remove_app(self):
        model, selected = self.app_tree.get_selection().get_selected()
        if selected is not None:
            app_id = model[selected][1]
            self.rules = app_rules.remove_application(self.rules, app_id, self.applications)
            self.refresh_apps()

    def add_engineering_page(self):
        box = self.page('工程詞彙')
        box.pack_start(button('管理單字母候選（A–Z）', lambda: self.notebook.set_current_page(self.letter_variants_page.page_index)), False, False, 0)
        box.pack_start(label('新增自己的工程詞、縮寫與符號。內建詞表保留，原始輸入始終是第一候選。'), False, False, 0)
        box.pack_start(label('中文別名僅供跨平台交換與維護，不注入原生中文候選。最多 500 筆，交換檔最多 256 KiB。'), False, False, 0)
        box.pack_start(button('載入自訂工程詞彙', lambda: self.guard(self.load_engineering)), False, False, 0)
        self.engineering_model = Gtk.ListStore(str, str, str, str, str)
        self.engineering_tree = Gtk.TreeView(model=self.engineering_model)
        for i, title in enumerate(['識別碼', '輸入碼／別名', '候選文字', '註解', '中文別名（交換用）']):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            column.set_visible(i != 0)
            column.set_resizable(True)
            self.engineering_tree.append_column(column)
        box.pack_start(self.engineering_tree, True, True, 0)
        self.engineering_revision = None
        self.engineering_loaded = False
        self.engineering_document = {'version': 1, 'terms': []}
        for group in ([('新增', self.edit_engineering), ('編輯', lambda: self.edit_engineering(True)),
                       ('刪除', self.remove_engineering), ('儲存詞彙', self.save_engineering)],
                      [('批次文字編輯', self.edit_engineering_text), ('匯入 JSON／TSV', self.import_engineering), ('匯出', self.export_engineering),
                       ('下載文字範本', self.export_engineering_template)]):
            actions = Gtk.Box(spacing=8)
            for title, callback in group:
                actions.pack_start(button(title, lambda cb=callback: self.guard(cb)), False, False, 0)
            box.pack_start(actions, False, False, 0)

    def refresh_engineering(self):
        self.engineering_model.clear()
        for term in self.engineering_document['terms']:
            self.engineering_model.append([term['id'], '、'.join(term['aliases']), '、'.join(term['outputs']),
                                           term['annotation'], '、'.join(term.get('zh_aliases', []))])

    def load_engineering(self):
        if self.engineering_loaded and self.engineering_document != self.initial_engineering and not self.confirm_discard():
            return
        data = store.read_bytes(store.data_dir() / 'engineering-terms.user.json')
        document = engineering.parse_import(data) if data is not None else {'version': 1, 'terms': []}
        self.engineering_revision = store.revision(data)
        self.engineering_document = document
        self.initial_engineering = copy.deepcopy(document)
        self.engineering_loaded = True
        self.refresh_engineering()

    def require_engineering(self):
        if not self.engineering_loaded:
            raise ValueError('請先載入工程詞彙')

    def edit_engineering(self, selected=False):
        self.require_engineering()
        term = None
        if selected:
            model, item = self.engineering_tree.get_selection().get_selected()
            if item is None:
                return
            term = next(t for t in self.engineering_document['terms'] if t['id'] == model[item][0])
        grouped = term is not None and (len(term['aliases']) != 1 or len(term['outputs']) != 1)
        dialog = Gtk.Dialog(title='工程詞彙', transient_for=self, modal=True)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認', Gtk.ResponseType.OK)
        if grouped:
            dialog.get_content_area().pack_start(label('此為舊版多值分組，保留輸入碼、候選及分類；可修改註解與中文別名。需要備份請選 Linux JSON。'), False, False, 5)
        entries = {}
        values = {'input': term['aliases'][0] if term else '', 'output': term['outputs'][0] if term else '',
                  'annotation': term['annotation'] if term else '',
                  'zh_aliases': json.dumps(term.get('zh_aliases', []) if term else [], ensure_ascii=False)}
        for key, title in [('input', '輸入碼（2–64 個 ASCII 可見字元）'), ('output', '候選文字'),
                           ('annotation', '註解'), ('zh_aliases', '中文別名 JSON 陣列，例如 ["水", "純水"]；無別名填 []')]:
            entries[key] = Gtk.Entry(text=values[key])
            entries[key].set_name('engineering-' + key)
            if grouped and key in ('input', 'output'):
                entries[key].set_text('、'.join(term['aliases' if key == 'input' else 'outputs']))
                entries[key].set_sensitive(False)
            dialog.get_content_area().pack_start(label(title), False, False, 5)
            dialog.get_content_area().pack_start(entries[key], False, False, 5)
        dialog.show_all()
        answer = dialog.run()
        values = {k: w.get_text() for k, w in entries.items()}
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        aliases = json.loads(values['zh_aliases'])
        if grouped:
            new_term = dict(term, annotation=values['annotation'], zh_aliases=aliases)
        else:
            new_term = engineering.make_term(values['input'], values['output'], values['annotation'], aliases)
            if term is not None:
                canonical = engineering.make_term(term['aliases'][0], term['outputs'][0], term['annotation'], term.get('zh_aliases', []))
                if term['id'] != canonical['id'] or term['category'] != canonical['category']:
                    # Legacy metadata is user data, not an identifier to silently replace.
                    new_term.update(id=term['id'], category=term['category'])
        proposed = copy.deepcopy(self.engineering_document)
        if term is None:
            proposed['terms'].append(new_term)
        else:
            index = next(i for i, t in enumerate(proposed['terms']) if t['id'] == term['id'])
            proposed['terms'][index] = new_term
        engineering.validate_document(proposed)
        self.engineering_document = proposed
        self.refresh_engineering()

    def remove_engineering(self):
        self.require_engineering()
        model, selected = self.engineering_tree.get_selection().get_selected()
        if selected is not None:
            term_id = model[selected][0]
            self.engineering_document['terms'] = [t for t in self.engineering_document['terms'] if t['id'] != term_id]
            self.refresh_engineering()

    def confirm_engineering_preview(self, incoming, proposed, conflicts, replace=False):
        dialog = Gtk.Dialog(title='匯入工程詞彙預覽', transient_for=self, modal=True)
        dialog.set_default_size(760, 420)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認匯入', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        added = len(proposed['terms']) - len(self.engineering_document['terms'])
        message = (f'以文字編輯結果取代目前 {len(self.engineering_document["terms"])} 筆，變更後 {len(proposed["terms"])} 筆；未列出的原詞條將移除。' if replace else f'新增 {added} 筆；{len(conflicts)} 筆相同識別碼保留本機。')
        box.pack_start(label(message + '確認只更新編輯畫面，仍須按「儲存詞彙」。'), False, False, 8)
        model = Gtk.ListStore(str, str, str, str, str)
        for term in incoming['terms']:
            model.append(['採用編輯' if replace else ('保留本機' if term['id'] in conflicts else '新增'), '、'.join(term['aliases']),
                          '、'.join(term['outputs']), term['annotation'], '、'.join(term.get('zh_aliases', []))])
        tree = Gtk.TreeView(model=model)
        for i, title in enumerate(['處理方式', '匯入輸入碼', '匯入候選', '匯入註解', '匯入中文別名']):
            tree.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i))
        scroll = Gtk.ScrolledWindow()
        scroll.add(tree)
        box.pack_start(scroll, True, True, 8)
        dialog.show_all()
        answer = dialog.run()
        dialog.destroy()
        return answer == Gtk.ResponseType.OK

    def edit_engineering_text(self):
        self.require_engineering()
        text = engineering.encode_tsv(self.engineering_document).decode('utf-8')
        dialog = Gtk.Dialog(title='工程詞彙批次文字編輯', transient_for=self, modal=True)
        dialog.set_default_size(800, 500)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '預覽變更', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.pack_start(label('以 Tab 分隔四欄。預覽確認後取代目前編輯內容，仍須儲存詞彙。中文別名僅供交換。'), False, False, 8)
        editor = Gtk.TextView()
        editor.set_monospace(True)
        editor.get_buffer().set_text(text)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        scroll.set_overlay_scrolling(False)
        scroll.add(editor)
        box.pack_start(scroll, True, True, 8)
        dialog.show_all()
        answer = dialog.run()
        buffer = editor.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        incoming = engineering.parse_import(text.encode('utf-8'))
        if self.confirm_engineering_preview(incoming, incoming, set(), replace=True):
            self.engineering_document = incoming
            self.refresh_engineering()
            self.status.set_text('批次編輯已預覽確認；尚未儲存，請按「儲存詞彙」')

    def import_engineering(self):
        self.require_engineering()
        path = self.choose_file('匯入 Windows JSON／TSV 或 Linux JSON 備份')
        if not path:
            return
        with open(path, 'rb') as handle:
            incoming = engineering.parse_import(handle.read(engineering.MAX_BYTES + 1))
        proposed = copy.deepcopy(self.engineering_document)
        known = {t['id'] for t in proposed['terms']}
        conflicts = {t['id'] for t in incoming['terms'] if t['id'] in known}
        proposed['terms'].extend(t for t in incoming['terms'] if t['id'] not in known)
        engineering.validate_document(proposed)
        if self.confirm_engineering_preview(incoming, proposed, conflicts):
            self.engineering_document = proposed
            self.refresh_engineering()
            self.status.set_text('匯入已預覽確認；尚未儲存，請按「儲存詞彙」')

    def export_engineering(self):
        self.require_engineering()
        dialog = Gtk.Dialog(title='匯出工程詞彙', transient_for=self, modal=True)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '下一步', Gtk.ResponseType.OK)
        formats = Gtk.ComboBoxText()
        for key, title in [('windows', 'Windows v2 JSON'), ('tsv', '文字 TSV（含範本）'),
                           ('linux', 'Linux JSON 無損備份（含識別碼、分類及分組）')]:
            formats.append(key, title)
        formats.set_active_id('windows')
        dialog.get_content_area().pack_start(formats, False, False, 8)
        dialog.get_content_area().pack_start(label('匯出目前編輯內容，不會儲存至輸入法。舊版分類或多值分組請選 Linux JSON。'), False, False, 8)
        dialog.show_all()
        answer = dialog.run()
        format_name = formats.get_active_id()
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        self.write_engineering_export(format_name)

    def write_engineering_export(self, format_name):
        self.require_engineering()
        encoders = {'windows': engineering.encode_windows_json, 'tsv': engineering.encode_tsv,
                    'linux': engineering.encode_linux_json}
        if format_name not in encoders:
            raise ValueError('不支援的工程詞彙格式')
        data = encoders[format_name](self.engineering_document)
        path = self.choose_file('儲存工程詞彙匯出檔', True)
        if path:
            store.export_bytes(path, data)
            self.status.set_text('已匯出目前編輯內容；輸入法中的詞彙未變更')

    def export_engineering_template(self):
        path = self.choose_file('儲存工程詞彙文字範本 TSV', True)
        if path:
            notice = '# Linux 說明：中文別名僅保存交換資料，不注入原生中文候選。\n'
            store.export_bytes(path, (notice + engineering.ENGINEERING_TEXT_TEMPLATE).encode('utf-8'))
            self.status.set_text('已儲存官方文字範本及 Linux 中文別名說明')

    def save_engineering(self):
        self.require_engineering()
        document = engineering.validate_document(self.engineering_document)
        if len(engineering.encode_linux_json(document)) + 1 > engineering.MAX_BYTES:
            raise ValueError('工程詞彙儲存檔超過 256 KiB')
        self.engineering_revision, backup = store.save_json(store.data_dir() / 'engineering-terms.user.json', document, self.engineering_revision)
        self.initial_engineering = copy.deepcopy(document)
        try:
            self.backend.reload()
        except Exception as error:
            raise ValueError('工程詞彙已儲存，但尚未載入輸入法：' + str(error)) from error
        self.status.set_text('工程詞彙已儲存' + ('；原檔已備份' if backup else ''))

    def add_desktop_page(self):
        box = self.page('外觀與系統快捷鍵')
        box.pack_start(label('候選框由 Fcitx／桌面面板呈現。字型、主題與候選外觀使用 Fcitx 的原生設定；GNOME Kimpanel 啟用時由擴充套件控制外觀。'), False, False, 0)
        box.pack_start(button('開啟 Fcitx 候選外觀設定', lambda: self.guard(lambda: self.backend.configure('classicui'))), False, False, 0)
        self.simplified_loaded = False
        self.initial_simplified = None
        self.simplified_toggle = Gtk.CheckButton(label='AI新酷音預設輸出簡體中文')
        self.simplified_toggle.set_sensitive(False)
        box.pack_start(label('繁簡預設由 Fcitx 簡繁轉換模組保存，只修改 AI新酷音。此項使用下方獨立按鈕儲存。'), False, False, 0)
        box.pack_start(button('載入繁簡預設', lambda: self.guard(self.load_simplified)), False, False, 0)
        box.pack_start(self.simplified_toggle, False, False, 0)
        box.pack_start(button('套用繁簡預設', lambda: self.guard(self.save_simplified)), False, False, 0)
        box.pack_start(button('開啟繁簡轉換設定' , lambda: self.guard(lambda: self.backend.configure('chttrans'))), False, False, 0)
        box.pack_start(button('開啟 Fcitx 系統與快捷鍵設定', lambda: self.guard(lambda: self.backend.call('Configure'))), False, False, 0)
        box.pack_start(label('本工具不會安裝桌面擴充套件、重啟輸入法或更改其他輸入法。位置偏移請依隨包 CARET_SETUP.txt 進行桌面對照。'), False, False, 0)

    def simplified_dirty(self):
        return getattr(self, 'simplified_loaded', False) and self.simplified_toggle.get_active() != self.initial_simplified

    def load_simplified(self):
        if self.simplified_dirty() and not self.confirm_discard():
            return
        from desktop_actions import get_default_simplified
        value = get_default_simplified(self.backend)
        self.simplified_toggle.set_active(value)
        self.initial_simplified = value
        self.simplified_loaded = True
        self.simplified_toggle.set_sensitive(True)

    def save_simplified(self):
        if not self.simplified_loaded:
            raise ValueError('請先載入繁簡預設')
        from desktop_actions import set_default_simplified
        value = set_default_simplified(self.backend, self.simplified_toggle.get_active(), expected_current=self.initial_simplified)
        self.simplified_toggle.set_active(value)
        self.initial_simplified = value
        self.status.set_text('已儲存 AI新酷音繁簡預設；其他輸入法的設定保留')

    def request_recovery(self):
        from desktop_actions import request_input_recovery
        result = request_input_recovery()
        self.status.set_text(f"已送出輸入恢復要求；{result['expires_in_seconds']} 秒內等待安全狀態處理，不會重啟輸入法或清除目前組字。")

    def add_other_page(self):
        box = self.page('其他與更新')
        box.pack_start(label('AI新酷音 Ubuntu 1.6.0-dev.ubuntu.1。英文補全離線運作；只有你按下檢查更新時才連線查詢 GitHub 發布資訊。'), False, False, 0)
        self.update_button = button('檢查 Ubuntu 更新', self.check_updates)
        box.pack_start(self.update_button, False, False, 0)
        self.update_status = label('尚未檢查更新')
        box.pack_start(self.update_status, False, False, 0)
        self.release_link = Gtk.LinkButton.new_with_label('https://github.com/edwardhome/chewing-kanata-lab/releases', '開啟官方下載頁')
        box.pack_start(self.release_link, False, False, 0)
        box.pack_start(button('要求安全恢復輸入狀態', lambda: self.guard(self.request_recovery)), False, False, 0)
        box.pack_start(button('重新載入輸入法設定', lambda: self.guard(self.reload_settings)), False, False, 0)
        box.pack_start(label('重新載入設定不重啟 Fcitx，不刪除詞庫。若輸入法程序本身失去回應，請先儲存工作，再自行登出登入。'), False, False, 0)

    def reload_settings(self):
        if self.dirty():
            raise ValueError('請先套用或放棄尚未儲存的變更')
        self.backend.reload()
        self.status.set_text('已要求重新載入設定；未重啟輸入法')

    def check_updates(self):
        self.update_button.set_sensitive(False)
        self.update_status.set_text('正在檢查 Ubuntu 更新…')
        def worker():
            try:
                from check_update import check_latest_ubuntu_release
                result = check_latest_ubuntu_release()
                message = ('有新版 Ubuntu ' + result['version'] + '，可按下方連結下載' if result['update_available'] else '已是最新版本（沒有較新的 Ubuntu 穩定版）') if result else '尚未找到 Ubuntu 發布'
            except Exception:
                result, message = None, '無法連線檢查更新；目前的離線輸入功能不受影響'
            def complete():
                if not self.closed:
                    self.update_status.set_text(message)
                    self.update_button.set_sensitive(True)
                    if result and result['url'].startswith('https://github.com/edwardhome/chewing-kanata-lab/releases/'):
                        asset_url = result.get('asset_url')
                        allowed = 'https://github.com/edwardhome/chewing-kanata-lab/releases/download/'
                        self.release_link.set_uri(asset_url if asset_url and asset_url.startswith(allowed) else result['url'])
                        self.release_link.set_label('下載 Ubuntu 安裝包' if asset_url and asset_url.startswith(allowed) else '開啟官方下載頁')
                return False
            GLib.idle_add(complete)
        threading.Thread(target=worker, daemon=True).start()

    def apply(self):
        if self.simplified_dirty():
            raise ValueError('請先在「外觀與系統快捷鍵」按「套用繁簡預設」，再套用其他設定')
        with store.configuration_lock():
            self.apply_locked()

    def apply_locked(self):
        values = dict(self.values)
        values.update({key: getter() for key, (getter, _) in self.fields.items()})
        if any(value is None for value in values.values()):
            raise ValueError('請先選擇有效設定值')
        store.validate_mappings(self.mappings, self.defaults)
        app_rules.validate_document(self.rules)
        current, _ = self.backend.get()
        if current != self.initial_values:
            raise ValueError('Fcitx 設定已被其他視窗修改，請關閉並重新開啟本設定視窗')
        if store.revision(store.read_bytes(store.config_dir() / 'f-layer.json')) != self.mapping_revision or store.revision(store.read_bytes(app_rules.config_path())) != self.rule_revision:
            raise ValueError('F 分層或 APP 規則已被其他視窗修改，請重新開啟')
        changes = []
        if self.mappings != self.initial_mappings:
            changes.append((store.config_dir() / 'f-layer.json', self.mappings, self.mapping_revision))
        if self.rules != self.initial_rules:
            changes.append((app_rules.config_path(), self.rules, self.rule_revision))
        shortcut_change = self.keybindings_page.pending_change()
        if shortcut_change is not None:
            changes.append(shortcut_change)
        written = []
        native_attempted = False
        try:
            for path, document, expected in changes:
                previous = store.read_bytes(path)
                updated, _ = store.save_json(path, document, expected)
                written.append((path, previous, updated))
            native_attempted = True
            self.backend.set(values)
            actual_values, _ = self.backend.get()
        except Exception as error:
            problems = []
            for path, previous, updated in reversed(written):
                try:
                    store.restore_bytes(path, previous, updated)
                except Exception as rollback_error:
                    problems.append(str(rollback_error))
            if native_attempted:
                try:
                    actual, _ = self.backend.get()
                    if actual == values:
                        self.backend.set(self.initial_values)
                    elif actual != self.initial_values:
                        problems.append('輸入法設定同時發生變動，未覆蓋新的設定')
                except Exception:
                    problems.append('無法確認輸入法目前設定，請重新開啟設定視窗確認')
            if problems:
                raise ValueError('套用未完成：' + str(error) + '；' + '；'.join(problems)) from error
            raise ValueError('套用失敗，已回復本次變更：' + str(error)) from error
        self.mapping_revision = store.revision(store.read_bytes(store.config_dir() / 'f-layer.json'))
        self.rule_revision = store.revision(store.read_bytes(app_rules.config_path()))
        self.initial_mappings = dict(self.mappings)
        self.initial_rules = copy.deepcopy(self.rules)
        self.keybindings_page.accepted()
        self.values = dict(actual_values)
        self.initial_values = dict(actual_values)
        for key, (_, setter) in self.fields.items():
            if key in actual_values:
                setter(actual_values[key])
        self.status.set_text('已套用。APP 預設模式在下次進入 APP 時生效。')

    def choose_file(self, title, save=False):
        dialog = Gtk.FileChooserDialog(title=title, transient_for=self,
            action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認', Gtk.ResponseType.OK)
        dialog.set_do_overwrite_confirmation(True)
        result = dialog.run()
        path = dialog.get_filename() if result == Gtk.ResponseType.OK else None
        dialog.destroy()
        return path

    def export_settings(self):
        path = self.choose_file('匯出 AI新酷音設定', True)
        if path:
            values = {key: getter() for key, (getter, _) in self.fields.items()}
            document = {'version': 1, 'input': values, 'f_layer': self.mappings, 'app_rules': self.rules, 'keybindings': self.keybindings_page.document}
            store.save_json(path, document, store.revision(store.read_bytes(path)))
            self.status.set_text('已匯出設定；不包含私人詞庫')

    def import_settings(self):
        path = self.choose_file('匯入 AI新酷音設定')
        if not path:
            return
        document, _ = store.load_json(path, {})
        if document.get('version') != 1 or not isinstance(document.get('input'), dict):
            raise ValueError('不支援的設定檔格式')
        store.validate_mappings(document.get('f_layer'), self.defaults)
        app_rules.validate_document(document.get('app_rules'))
        shortcuts = document.get('keybindings', self.keybindings_page.document)
        import keybindings
        keybindings.validate_document(shortcuts)
        for key, value in document['input'].items():
            if key in self.fields:
                self.fields[key][1](value)
        self.mappings = document['f_layer']
        self.rules = document['app_rules']
        self.keybindings_page.document = shortcuts
        self.keybindings_page.refresh()
        self.refresh_keys()
        self.refresh_apps()
        self.status.set_text('已載入匯入內容，檢查後按「套用」才會儲存')


def main():
    try:
        window = Preferences()
        window.show_all()
        Gtk.main()
    except Exception as error:
        dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, text='無法開啟 AI新酷音設定')
        dialog.format_secondary_text(str(error))
        dialog.run()
        dialog.destroy()
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
