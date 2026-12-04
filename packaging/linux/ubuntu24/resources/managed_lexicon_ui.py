#!/usr/bin/env python3
"""GTK management UI for the explicit, independent cross-platform dictionary."""
from pathlib import Path
from gi.repository import Gtk
import settings_store
from ai_chewing_lexicon import ManagedLexiconStore, decode

KINDS = {'zh_phrase':'中文詞彙','english_term':'英文詞彙','technical_alias':'工程詞彙','unicode_mapping':'符號映射'}


class ManagedLexiconPage:
    def __init__(self, parent, label, button):
        self.parent = parent
        self.label, self.button = label, button
        self.store = None
        self.value = None
        self.state = None
        self.refreshing = False
        self.page_index = 0
        self.page_size = 50
        box = parent.page('使用者與工程詞庫')
        box.pack_start(label('管理跨平台詞庫副本，支援新增、編輯、匯入、匯出與回復。這份詞庫與原生注音自動學習詞庫分開保存。中文詞彙與中文關聯僅供管理、交換，不注入原生中文候選。'), False, False, 0)
        box.pack_start(button('載入管理詞庫', lambda: parent.guard(self.load)), False, False, 0)
        self.enabled = Gtk.CheckButton(label='啟用管理詞庫英文、工程與符號候選（不含中文）')
        self.enabled.set_sensitive(False)
        self.enabled.connect('toggled', lambda *_: None if self.refreshing else parent.guard(self.toggle))
        box.pack_start(self.enabled, False, False, 0)
        self.query = Gtk.SearchEntry(placeholder_text='搜尋文字、讀音或註解')
        self.query.connect('search-changed', lambda *_: self.reset_page())
        box.pack_start(self.query, False, False, 0)
        self.kind_filter = Gtk.ComboBoxText()
        self.kind_filter.append('', '全部類型')
        for key, title in KINDS.items(): self.kind_filter.append(key, title)
        self.kind_filter.set_active_id('')
        self.kind_filter.connect('changed', lambda *_: self.reset_page())
        box.pack_start(self.kind_filter, False, False, 0)
        self.model = Gtk.ListStore(str, str, str, str, str, str)
        self.tree = Gtk.TreeView(model=self.model)
        self.tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        for i, title in enumerate(['識別碼', '類型', '文字', '讀音／輸入碼', '註解', '已有中文關聯（交換用）']):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            column.set_visible(i != 0)
            column.set_resizable(True)
            self.tree.append_column(column)
        box.pack_start(self.tree, True, True, 0)
        navigation = Gtk.Box(spacing=8)
        self.prev_page = button('上一頁', lambda: self.change_page(-1))
        self.next_page = button('下一頁', lambda: self.change_page(1))
        self.page_info = label('每頁 50 筆；選取限目前頁面')
        navigation.pack_start(self.prev_page, False, False, 0)
        navigation.pack_start(self.next_page, False, False, 0)
        navigation.pack_start(self.page_info, False, False, 0)
        box.pack_start(navigation, False, False, 0)
        self.info = label('尚未載入')
        box.pack_start(self.info, False, False, 0)
        actions = Gtk.Box(spacing=8)
        for title, callback in [('新增', self.edit), ('編輯', lambda: self.edit(True)), ('刪除選取', self.delete),
                                ('匯入／預覽', self.import_file), ('匯出', self.export_file), ('回復前一版', self.rollback)]:
            actions.pack_start(button(title, lambda cb=callback: parent.guard(cb)), False, False, 0)
        box.pack_start(actions, False, False, 0)

    def load(self):
        if self.store is None:
            self.store = ManagedLexiconStore(settings_store.data_dir() / 'managed-lexicon')
        self.value, self.state = self.store.load_snapshot()
        self.refreshing = True
        self.enabled.set_sensitive(True)
        self.enabled.set_active(self.state['enabled'])
        self.refreshing = False
        self.refresh_rows()
        self.info.set_text(f"共 {self.state['count']} 筆、{len(self.value['relations'])} 條關聯；已載入管理詞庫" + ('（主檔異常，使用已驗證備份）' if self.state.get('recovered') else ''))

    def require_loaded(self):
        if self.store is None or self.value is None:
            raise ValueError('請先載入管理詞庫')

    @staticmethod
    def relation_summaries(value):
        entries = {e['entry_id']: e for e in value['document']['entries']}
        result = {key: [] for key in entries}
        for relation in value['relations']:
            source, target = relation['source_id'], relation['target_id']
            for own, other in ((source, target), (target, source)):
                entry = entries[other]
                result[own].append(entry['text'] + ' / ' + entry['reading'])
        return {key: '；'.join(items) for key, items in result.items()}

    def reset_page(self):
        self.page_index = 0
        self.refresh_rows()

    def change_page(self, delta):
        self.page_index = max(0, self.page_index + delta)
        self.refresh_rows()

    def refresh_rows(self):
        self.model.clear()
        if not self.value:
            return
        needle = self.query.get_text().casefold()
        kind = self.kind_filter.get_active_id()
        summaries = self.relation_summaries(self.value)
        entries = [e for e in self.value['document']['entries'] if (not kind or e['term_type'] == kind)
                   and (not needle or needle in ' '.join(str(e.get(k, '')) for k in ('text', 'reading', 'annotation')).casefold()
                        or needle in summaries[e['entry_id']].casefold())]
        pages = max(1, (len(entries) + self.page_size - 1) // self.page_size)
        self.page_index = min(self.page_index, pages - 1)
        begin = self.page_index * self.page_size
        for entry in entries[begin:begin + self.page_size]:
            self.model.append([entry['entry_id'], KINDS[entry['term_type']], entry['text'], entry['reading'],
                               entry.get('annotation', '') or '', summaries[entry['entry_id']]])
        self.prev_page.set_sensitive(self.page_index > 0)
        self.next_page.set_sensitive(self.page_index + 1 < pages)
        self.page_info.set_text(f'第 {self.page_index + 1}／{pages} 頁，共 {len(entries)} 筆；每頁 {self.page_size} 筆，選取限目前頁面')

    def selected(self):
        model, paths = self.tree.get_selection().get_selected_rows()
        return [model[path][0] for path in paths]

    def preview_table(self, value):
        model = Gtk.ListStore(str, str, str, str, str, str)
        summaries = self.relation_summaries(value)
        for entry in value['document']['entries']:
            model.append([KINDS[entry['term_type']], entry['text'], entry['reading'], entry.get('annotation', '') or '',
                          entry['review']['status'], summaries[entry['entry_id']]])
        tree = Gtk.TreeView(model=model)
        for i, title in enumerate(['類型', '文字', '讀音／輸入碼', '註解', '來源審核標示', '中文關聯（交換用）']):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            column.set_resizable(True)
            tree.append_column(column)
        scroll = Gtk.ScrolledWindow()
        scroll.add(tree)
        return scroll

    def confirm_preview(self, preview, replace=False):
        dialog = Gtk.Dialog(title='全量覆蓋預覽' if replace else '套用詞庫變更預覽', transient_for=self.parent, modal=True)
        dialog.set_default_size(900, 520)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '確認全量覆蓋' if replace else '確認儲存', Gtk.ResponseType.OK)
        value = preview['value']
        count, relations = len(value['document']['entries']), len(value['relations'])
        text = f'變更後共 {count} 筆、{relations} 條關聯。下表列出完整結果；確認後儲存新版本並保留前一版。'
        if replace:
            retained = {e['entry_id'] for e in value['document']['entries']}
            removed = sum(e['entry_id'] not in retained for e in self.store.load()['document']['entries'])
            text = f'全量覆蓋：不在匯入結果內的 {removed} 筆本機詞條將移除。' + text
        if preview.get('case_collisions'):
            text += f" 同輸入碼含 {len(preview['case_collisions'])} 組不同候選，保留供選擇。"
        content = dialog.get_content_area()
        content.pack_start(self.label(text), False, False, 8)
        content.pack_start(self.label('外部審核標示不等於本機批准。中文詞彙僅管理與交換，不注入原生中文候選。'), False, False, 8)
        content.pack_start(self.preview_table(value), True, True, 8)
        dialog.show_all()
        answer = dialog.run()
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            self.store.discard(preview['token'])
            return False
        self.store.approve(preview['token'])
        self.load()
        try:
            self.parent.backend.reload()
        except Exception as error:
            raise ValueError('詞庫已儲存，但尚未載入輸入法：' + str(error)) from error
        self.parent.status.set_text('詞庫已儲存')
        return True

    def edit(self, selected=False):
        self.require_loaded()
        original = None
        if selected:
            ids = self.selected()
            if len(ids) != 1:
                raise ValueError('請選擇一筆詞彙進行編輯')
            original = next(e for e in self.value['document']['entries'] if e['entry_id'] == ids[0])
        dialog = Gtk.Dialog(title='管理詞彙', transient_for=self.parent, modal=True)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '預覽', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        kind = Gtk.ComboBoxText()
        for key, name in KINDS.items(): kind.append(key, name)
        kind.set_active_id(original['term_type'] if original else 'english_term')
        if original:
            summary = self.relation_summaries(self.value)[original['entry_id']]
            box.pack_start(self.label('已有中文關聯（保留）：' + (summary or '無')), False, False, 5)
        box.pack_start(self.label('詞彙類型'), False, False, 5)
        box.pack_start(kind, False, False, 5)
        fields = {}
        for key, title in [('text','候選文字'), ('reading','注音讀音（以 - 分節）／英文輸入碼'), ('annotation','註解'),
                           ('alias','新增中文名稱（選填）'), ('alias_reading','中文名稱的確認讀音（填中文名稱時必填）')]:
            fields[key] = Gtk.Entry(text=(original or {}).get(key,'') or '')
            box.pack_start(self.label(title), False, False, 5)
            box.pack_start(fields[key], False, False, 5)
        dialog.show_all()
        answer = dialog.run()
        data = {k: w.get_text() for k, w in fields.items()}
        data['term_type'] = kind.get_active_id()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            self.confirm_preview(self.store.preview_edit(edit=data, old_id=original['entry_id'] if original else None, expected_revision=self.state['revision']))

    def delete(self):
        self.require_loaded()
        ids = self.selected()
        if not ids: raise ValueError('請先選取要刪除的詞彙')
        self.confirm_preview(self.store.preview_edit(delete_ids=ids, expected_revision=self.state['revision']))

    def choose_import_entries(self, value):
        dialog = Gtk.Dialog(title='選擇匯入詞條與方式', transient_for=self.parent, modal=True)
        dialog.set_default_size(820, 480)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '下一步：預覽', Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.pack_start(self.label(f"來源共 {len(value['document']['entries'])} 筆、{len(value['relations'])} 條關聯。中文關聯的另一端會一併加入，完整結果在下一步確認。"), False, False, 8)
        replace = Gtk.CheckButton(label='全量覆蓋本機管理詞庫（移除未包含的本機詞條，下一步須再次確認）')
        box.pack_start(replace, False, False, 8)
        model = Gtk.ListStore(bool, str, str, str, str)
        for entry in value['document']['entries']:
            model.append([True, entry['entry_id'], KINDS[entry['term_type']], entry['text'], entry['reading']])
        tree = Gtk.TreeView(model=model)
        renderer = Gtk.CellRendererToggle()
        renderer.connect('toggled', lambda _, path: model.set_value(model.get_iter(path), 0, not model[path][0]))
        tree.append_column(Gtk.TreeViewColumn('匯入', renderer, active=0))
        for i, title in ((2, '類型'), (3, '文字'), (4, '讀音／輸入碼')):
            tree.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i))
        actions = Gtk.Box(spacing=8)
        def mark_all(active):
            for row in model: row[0] = active
        actions.pack_start(self.button('全部選取', lambda: mark_all(True)), False, False, 0)
        actions.pack_start(self.button('取消全選', lambda: mark_all(False)), False, False, 0)
        box.pack_start(actions, False, False, 8)
        scroll = Gtk.ScrolledWindow()
        scroll.add(tree)
        box.pack_start(scroll, True, True, 8)
        dialog.show_all()
        answer = dialog.run()
        ids, replacing = [row[1] for row in model if row[0]], replace.get_active()
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            return None
        if not ids and value['document']['entries']:
            raise ValueError('請至少選擇一筆匯入詞條')
        return ids, replacing

    def import_file(self):
        self.require_loaded()
        path = self.parent.choose_file('匯入跨平台詞庫 SQLite／JSON')
        if not path: return
        with open(path, 'rb') as handle: data = handle.read(16 * 1024 * 1024 + 1)
        if len(data) > 16 * 1024 * 1024: raise ValueError('匯入檔案超過大小限制')
        choice = self.choose_import_entries(decode(data))
        if choice is None:
            return
        selected_ids, replace = choice
        preview = self.store.preview_import(data, selected_ids=selected_ids, replace=replace)
        conflicts = preview.get('conflicts', [])
        if conflicts:
            dialog = Gtk.Dialog(title='匯入衝突：逐項選擇', transient_for=self.parent, modal=True)
            dialog.set_default_size(700, 450)
            dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '繼續預覽', Gtk.ResponseType.OK)
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
            content.pack_start(self.label('預設保留本機；勾選才採用匯入項目。'), False, False, 0)
            checks = []
            for conflict in conflicts:
                incoming = conflict['incoming']
                item = Gtk.CheckButton(label=f"採用匯入：{incoming['text']} / {incoming['reading']} / {incoming.get('annotation', '') or ''}")
                content.pack_start(item, False, False, 0)
                checks.append((incoming['entry_id'], item))
            scroll = Gtk.ScrolledWindow()
            scroll.add(content)
            dialog.get_content_area().pack_start(scroll, True, True, 0)
            dialog.show_all()
            answer = dialog.run()
            incoming_ids = [key for key, item in checks if item.get_active()]
            dialog.destroy()
            self.store.discard(preview['token'])
            if answer != Gtk.ResponseType.OK: return
            preview = self.store.preview_import(data, selected_ids=selected_ids, choose_incoming=incoming_ids, replace=replace)
        self.confirm_preview(preview, replace=replace)

    def export_file(self):
        self.require_loaded()
        dialog = Gtk.Dialog(title='匯出詞庫', transient_for=self.parent, modal=True)
        dialog.add_buttons('取消', Gtk.ResponseType.CANCEL, '下一步', Gtk.ResponseType.OK)
        fmt = Gtk.ComboBoxText()
        fmt.append('sqlite', 'SQLite（包含中文名稱關聯）')
        fmt.append('json', 'JSON（僅適用無關聯的詞條）')
        fmt.set_active_id('sqlite')
        only_selected = Gtk.CheckButton(label='僅匯出已選取的詞彙')
        only_selected.set_sensitive(bool(self.selected()))
        dialog.get_content_area().pack_start(fmt, False, False, 8)
        dialog.get_content_area().pack_start(only_selected, False, False, 8)
        dialog.show_all()
        answer = dialog.run()
        format_name, selected_ids = fmt.get_active_id(), self.selected() if only_selected.get_active() else None
        dialog.destroy()
        if answer != Gtk.ResponseType.OK: return
        data = self.store.export(format=format_name, selected_ids=selected_ids)
        path = self.parent.choose_file('儲存匯出詞庫', True)
        if not path: return
        settings_store.export_bytes(path, data)
        self.parent.status.set_text('已匯出詞庫')

    def toggle(self):
        self.require_loaded()
        self.store.set_enabled(self.enabled.get_active(), self.state['revision'])
        self.load()
        try:
            self.parent.backend.reload()
        except Exception as error:
            raise ValueError('詞庫已儲存，但尚未載入輸入法：' + str(error)) from error

    def rollback(self):
        self.require_loaded()
        if not self.state['has_previous']: raise ValueError('尚無可回復的前一版')
        dialog = Gtk.MessageDialog(transient_for=self.parent, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL, text='回復前一版管理詞庫？')
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            self.store.rollback(self.state['revision'])
            self.parent.backend.reload()
            self.load()
