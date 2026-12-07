#!/usr/bin/env python3
"""Headless GTK checks use a fake controller and isolated XDG only."""
import copy
import json
import os
from pathlib import Path
import sys
import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent / 'resources'))
from ai_chewing_settings import Preferences, Gtk, GLib
import settings_store as store
import engineering_exchange as engineering
import ai_chewing_lexicon as lexicon

class FakeController:
    def __init__(self):
        self.values={'Layout':'Default Keyboard','FHoldDelayMs':'150','EnableAppInputRules':'True','OllamaModel':''}
        self.schema=[['ChewingConfig',[
            ['Layout','Enum','鍵盤配置','Default Keyboard',{'Enum':{'0':'Default Keyboard','1':'ETen Keyboard'},'EnumI18n':{'0':'預設鍵盤','1':'倚天鍵盤'}}],
            ['FHoldDelayMs','Integer','F 延遲','150',{'IntMin':'100','IntMax':'1000'}],
            ['EnableAppInputRules','Boolean','APP 規則','True',{}],
            ['OllamaModel','String','模型','',{}]]]]
        self.saved=[]
        self.reloads=0
    def get(self): return copy.deepcopy((self.values,self.schema))
    def set(self,values): self.values=copy.deepcopy(values); self.saved.append(copy.deepcopy(values))
    def reload(self): self.reloads+=1

class SettingsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get('CKAI_SETTINGS_TEST_ISOLATED'):
            raise RuntimeError('Explicit isolated test environment required')
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="gtk-case-",dir=os.environ["TMPDIR"])
        self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{"XDG_CONFIG_HOME":temp.name+"/config","XDG_DATA_HOME":temp.name+"/data"})
        env.start()
        self.addCleanup(env.stop)
        self.backend=FakeController()
        self.window=Preferences(self.backend)
        self.addCleanup(self.window.destroy)
    def test_native_form_and_keyboard(self):
        self.assertEqual(self.window.fields['Layout'][0](),'Default Keyboard')
        self.assertEqual(len(self.window.key_buttons),48)
        self.window.fields['Layout'][1]('ETen Keyboard')
        self.window.apply()
        self.assertEqual(self.backend.saved[-1]['Layout'],'ETen Keyboard')
    def test_f_edit_save_and_default_restore(self):
        self.window.mappings={'74':'λ','84':''}
        self.window.apply()
        self.assertEqual(store.load_json(store.config_dir()/'f-layer.json',{})[0],{'74':'λ','84':''})
        self.window.reset_f()
        self.window.apply()
        self.assertEqual(store.load_json(store.config_dir()/'f-layer.json',{})[0],{})
    def test_default_app_list_and_add(self):
        self.assertTrue(any(r['app_id']=='org.gnome.ptyxis' for r in self.window.rules['rules']))
        self.window.rules['rules'].append({'app_id':'synthetic-editor','display_name':'測試編輯器','mode':'bopomofo'})
        self.window.apply()
        self.assertTrue(any(r['app_id']=='synthetic-editor' for r in store.load_json(store.config_dir()/'app-rules.json',{})[0]['rules']))
    def test_native_concurrent_change_prevents_writes(self):
        self.backend.values['Layout']='ETen Keyboard'
        self.window.mappings={'74':'x'}
        with self.assertRaises(ValueError): self.window.apply()
        self.assertFalse(self.backend.saved)
    def test_f_invalid_output_prevents_apply(self):
        self.window.mappings={'74':'ab'}
        with self.assertRaises(ValueError): self.window.apply()
        self.assertFalse(self.backend.saved)
    def test_engineering_explicit_load_and_save(self):
        self.assertFalse(self.window.engineering_loaded)
        self.window.load_engineering()
        self.window.engineering_document={'version':1,'terms':[{'id':'synthetic','category':'user','aliases':['hello'],'outputs':['hello_world'],'annotation':'test'}]}
        self.window.save_engineering()
        self.assertEqual(self.backend.reloads,1)
    def test_failed_native_save_rolls_back_all_files(self):
        fpath=store.config_dir()/'f-layer.json'
        apath=store.config_dir()/'app-rules.json'
        before=(store.read_bytes(fpath),store.read_bytes(apath))
        self.window.mappings={'74':'λ'}
        self.window.rules['rules'].append({'app_id':'failure-test','display_name':'測試','mode':'english'})
        def fail(values): raise RuntimeError('synthetic D-Bus failure')
        self.backend.set=fail
        with self.assertRaises(ValueError): self.window.apply()
        self.assertEqual((store.read_bytes(fpath),store.read_bytes(apath)),before)
        self.assertEqual(self.window.initial_mappings,{})

    def test_backend_normalization_is_read_back(self):
        def normalize(values):
            self.backend.values=dict(values,FHoldDelayMs='200')
        self.backend.set=normalize
        self.window.apply()
        self.assertEqual(self.window.fields['FHoldDelayMs'][0](),'200')
        self.window.apply()
        self.assertFalse(self.window.dirty())

    def test_invalid_engineering_reload_does_not_advance_revision(self):
        self.window.load_engineering()
        old=self.window.engineering_revision
        path=store.data_dir()/'engineering-terms.user.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('{invalid')
        with self.assertRaises(ValueError): self.window.load_engineering()
        self.assertEqual(self.window.engineering_revision,old)
        with self.assertRaises(ValueError): self.window.save_engineering()
        self.assertEqual(path.read_text(),'{invalid')

    def test_managed_page_uses_independent_store(self):
        page=self.window.managed_page
        self.assertIsNone(page.store)
        page.load()
        self.assertEqual(page.state['count'],0)
        preview=page.store.preview_edit(edit={'term_type':'english_term','reading':'proj','text':'project','annotation':'test','alias':'','alias_reading':''})
        page.store.approve(preview['token'])
        page.load()
        self.assertEqual(len(page.model),1)
        page.store.set_enabled(True,page.state['revision'])
        page.load()
        self.assertTrue(page.enabled.get_active())
        self.assertFalse((store.data_dir()/'userphrase.dat').exists())

    def engineering_fixture(self):
        self.window.load_engineering()
        self.window.engineering_document = {'version': 1, 'terms': [engineering.make_term('H2O', 'H₂O', '水', ['水', '純水'])]}
        self.window.refresh_engineering()
        return self.window.engineering_document

    def fake_edit_dialog(self, values, answer=Gtk.ResponseType.OK):
        def run(dialog):
            for widget in dialog.get_content_area().get_children():
                if isinstance(widget, Gtk.Entry):
                    name = widget.get_name().removeprefix('engineering-')
                    if name in values: widget.set_text(values[name])
            return answer
        return patch.object(Gtk.Dialog, 'run', run)

    def test_engineering_dialog_add_edit_and_alias_persistence(self):
        self.window.load_engineering()
        with self.fake_edit_dialog({'input':'H2O', 'output':'H₂O', 'annotation':'水', 'zh_aliases':'["水","純水"]'}):
            self.window.edit_engineering()
        self.assertEqual(self.window.engineering_document['terms'][0], engineering.make_term('H2O','H₂O','水',['水','純水']))
        self.assertEqual(self.window.engineering_model[0][4], '水、純水')
        self.assertTrue(self.window.dirty())
        self.window.engineering_tree.get_selection().select_path(0)
        old_id = self.window.engineering_document['terms'][0]['id']
        with self.fake_edit_dialog({'input':'CH4','output':'CH₄','annotation':'甲烷','zh_aliases':'["甲烷"]'}):
            self.window.edit_engineering(True)
        self.assertNotEqual(self.window.engineering_document['terms'][0]['id'], old_id)
        self.window.save_engineering()
        self.assertFalse(self.window.dirty())
        self.window.load_engineering()
        self.assertEqual(self.window.engineering_document['terms'][0]['zh_aliases'],['甲烷'])

    def test_engineering_invalid_alias_and_cancel_preserve_draft(self):
        before = copy.deepcopy(self.engineering_fixture())
        with self.fake_edit_dialog({'input':'CH4','output':'CH₄','zh_aliases':'[" 甲烷"]'}):
            with self.assertRaises(ValueError): self.window.edit_engineering()
        self.assertEqual(self.window.engineering_document,before)
        with self.fake_edit_dialog({'input':'CH4','output':'CH₄'}, Gtk.ResponseType.CANCEL): self.window.edit_engineering()
        self.assertEqual(self.window.engineering_document,before)

    def test_engineering_batch_text_edit_requires_preview_before_replacement(self):
        before=copy.deepcopy(self.engineering_fixture())
        def run(dialog):
            def walk(widget):
                if isinstance(widget,Gtk.TextView): widget.get_buffer().set_text('CH4\tCH₄\t甲烷\t["甲烷"]\n')
                if isinstance(widget,Gtk.Container):
                    for child in widget.get_children(): walk(child)
            walk(dialog)
            return Gtk.ResponseType.OK
        seen={}
        def preview(incoming,proposed,conflicts,replace=False):
            seen['replace']=replace
            return False
        self.window.confirm_engineering_preview=preview
        with patch.object(Gtk.Dialog,'run',run): self.window.edit_engineering_text()
        self.assertTrue(seen['replace'])
        self.assertEqual(self.window.engineering_document,before)
        self.window.confirm_engineering_preview=lambda *args,**kwargs:True
        with patch.object(Gtk.Dialog,'run',run): self.window.edit_engineering_text()
        self.assertEqual(self.window.engineering_document['terms'],[engineering.make_term('CH4','CH₄','甲烷',['甲烷'])])
        self.assertTrue(self.window.dirty())
        self.assertFalse((store.data_dir()/'engineering-terms.user.json').exists())

    def test_engineering_import_preview_cancel_accept_then_save(self):
        self.window.load_engineering()
        path = Path(os.environ['XDG_DATA_HOME']).parent / 'incoming.tsv'
        path.write_text('CH4\tCH₄\t甲烷\t["甲烷"]\n')
        self.window.choose_file = lambda *args: path
        self.window.confirm_engineering_preview = lambda *args: False
        self.window.import_engineering()
        self.assertEqual(self.window.engineering_document['terms'],[])
        self.window.confirm_engineering_preview = lambda *args: True
        self.window.import_engineering()
        self.assertTrue(self.window.dirty())
        self.assertFalse((store.data_dir()/'engineering-terms.user.json').exists())
        self.window.save_engineering()
        self.assertEqual(store.load_json(store.data_dir()/'engineering-terms.user.json',{})[0]['terms'][0]['zh_aliases'],['甲烷'])

    def test_engineering_preview_displays_rows_and_conflicts(self):
        doc=self.engineering_fixture()
        observed={}
        def run(dialog):
            def walk(widget):
                if isinstance(widget,Gtk.TreeView): observed['row']=list(widget.get_model()[0])
                if isinstance(widget,Gtk.Container):
                    for child in widget.get_children(): walk(child)
            walk(dialog)
            return Gtk.ResponseType.CANCEL
        with patch.object(Gtk.Dialog,'run',run):
            self.assertFalse(self.window.confirm_engineering_preview(doc,doc,{doc['terms'][0]['id']}))
        self.assertEqual(observed['row'],['保留本機','H2O','H₂O','水','水、純水'])

    def test_engineering_import_conflict_keeps_local_explicitly(self):
        before=copy.deepcopy(self.engineering_fixture())
        incoming=copy.deepcopy(before); incoming['terms'][0]['annotation']='different'
        path=Path(os.environ['XDG_DATA_HOME']).parent/'incoming.json'
        path.write_bytes(engineering.encode_windows_json(incoming))
        self.window.choose_file=lambda *args:path
        observed={}
        def confirm(incoming, proposed, conflicts):
            observed['conflicts']=conflicts
            return True
        self.window.confirm_engineering_preview=confirm
        self.window.import_engineering()
        self.assertEqual(observed['conflicts'],{before['terms'][0]['id']})
        self.assertEqual(self.window.engineering_document,before)

    def test_engineering_export_three_formats_preserves_unsaved_state(self):
        before=copy.deepcopy(self.engineering_fixture())
        path=Path(os.environ['XDG_DATA_HOME']).parent/'output'
        self.window.choose_file=lambda *args:path
        for name in ('windows','tsv','linux'):
            self.window.write_engineering_export(name)
            self.assertEqual(engineering.parse_import(path.read_bytes()),before)
        self.assertTrue(self.window.dirty())
        self.assertFalse((store.data_dir()/'engineering-terms.user.json').exists())
        self.assertEqual(self.window.engineering_document,before)

    def test_engineering_legacy_metadata_backup_and_edit_preserved(self):
        self.window.load_engineering()
        legacy={'id':'legacy-id','category':'materials','aliases':['water','h2o'],'outputs':['H₂O','水'],'annotation':'水','zh_aliases':['純水']}
        self.window.engineering_document={'version':1,'terms':[legacy]}
        self.window.refresh_engineering()
        self.window.engineering_tree.get_selection().select_path(0)
        with self.fake_edit_dialog({'annotation':'保留分類','zh_aliases':'["水"]'}): self.window.edit_engineering(True)
        expected=dict(legacy,annotation='保留分類',zh_aliases=['水'])
        self.assertEqual(self.window.engineering_document['terms'][0],expected)
        path=Path(os.environ['XDG_DATA_HOME']).parent/'backup.json'
        self.window.choose_file=lambda *args:path
        with self.assertRaises(ValueError): self.window.write_engineering_export('windows')
        self.window.write_engineering_export('linux')
        self.assertEqual(engineering.parse_import(path.read_bytes())['terms'][0],expected)

    def test_engineering_reload_cancel_and_external_revision_protect_data(self):
        before=copy.deepcopy(self.engineering_fixture())
        self.window.confirm_discard=lambda:False
        self.window.load_engineering()
        self.assertEqual(self.window.engineering_document,before)
        path=store.data_dir()/'engineering-terms.user.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        newer=engineering.encode_linux_json({'version':1,'terms':[engineering.make_term('CH4','CH₄')]})
        path.write_bytes(newer)
        with self.assertRaises(ValueError): self.window.save_engineering()
        self.assertEqual(path.read_bytes(),newer)
        self.assertEqual(self.window.engineering_document,before)
        self.assertTrue(self.window.dirty())

    def test_engineering_template_download_and_invalid_import_no_mutation(self):
        before=copy.deepcopy(self.engineering_fixture())
        path=Path(os.environ['XDG_DATA_HOME']).parent/'template.tsv'
        self.window.choose_file=lambda *args:path
        self.window.export_engineering_template()
        self.assertIn('不注入原生中文候選',path.read_text())
        self.assertIn(engineering.ENGINEERING_TEXT_TEMPLATE,path.read_text())
        self.assertEqual(engineering.parse_import(path.read_bytes())['terms'],[])
        path.write_text('broken TSV')
        with self.assertRaises(ValueError): self.window.import_engineering()
        self.assertEqual(self.window.engineering_document,before)

    def test_managed_stale_delete_keeps_newer_annotation(self):
        page=self.window.managed_page; page.load()
        edit={'term_type':'english_term','reading':'proj','text':'project','annotation':'old','alias':'','alias_reading':''}
        preview=page.store.preview_edit(edit=edit,expected_revision=page.state['revision'])
        page.store.approve(preview['token']); page.load()
        identity=page.value['document']['entries'][0]['entry_id']
        page.tree.get_selection().select_path(0)
        preview=page.store.preview_edit(edit=dict(edit,annotation='new'),old_id=identity,expected_revision=page.state['revision'])
        page.store.approve(preview['token'])
        with self.assertRaises(ValueError): page.delete()
        self.assertEqual(page.store.load()['document']['entries'][0]['annotation'],'new')

    def managed_fixture(self, count=1, chinese=False):
        page=self.window.managed_page; page.load()
        value=lexicon.empty()
        for i in range(count):
            edit={'term_type':'english_term','reading':'word'+str(i),'text':'word'+str(i),'annotation':'test','alias':'','alias_reading':''}
            if chinese and i == 0: edit.update(alias='水',alias_reading='ㄕㄨㄟˇ')
            value=lexicon.edit_value(value,edit,None,())
        preview=page.store.preview_import(lexicon.encode(value))
        page.store.approve(preview['token']); page.load()
        return page

    def test_managed_type_filter_pagination_and_relation_summary(self):
        page=self.managed_fixture(52,True)
        self.assertEqual(len(page.model),50)
        self.assertTrue(page.next_page.get_sensitive())
        page.change_page(1)
        self.assertEqual(len(page.model),3)
        page.kind_filter.set_active_id('zh_phrase')
        self.assertEqual(page.page_index,0)
        self.assertEqual(len(page.model),1)
        self.assertIn('word0',page.model[0][5])
        page.kind_filter.set_active_id('english_term')
        self.assertIn('水 / ㄕㄨㄟˇ',page.model[0][5])
        page.query.set_text('word51'); page.reset_page()
        self.assertEqual(len(page.model),1)
        self.assertIn('1 條關聯',page.info.get_text())

    def test_managed_import_selection_and_replace_reaches_preview(self):
        page=self.managed_fixture()
        value=lexicon.edit_value(lexicon.empty(),{'term_type':'english_term','reading':'newterm','text':'newterm','annotation':'new','alias':'水','alias_reading':'ㄕㄨㄟˇ'},None,())
        path=Path(os.environ['XDG_DATA_HOME']).parent/'selected.sqlite'
        path.write_bytes(lexicon.encode(value))
        self.window.choose_file=lambda *args:path
        chosen=next(e['entry_id'] for e in value['document']['entries'] if e['term_type']=='english_term')
        page.choose_import_entries=lambda value:([chosen],True)
        seen={}
        def preview(result,replace=False):
            seen.update(result=result,replace=replace)
            page.store.discard(result['token'])
            return False
        page.confirm_preview=preview
        page.import_file()
        self.assertTrue(seen['replace'])
        self.assertEqual(len(seen['result']['value']['document']['entries']),2)
        self.assertEqual(len(seen['result']['value']['relations']),1)
        self.assertEqual(page.store.load()['document']['entries'][0]['text'],'word0')

    def test_managed_selection_dialog_returns_checked_rows_and_replace(self):
        page=self.managed_fixture(2)
        def run(dialog):
            def walk(widget):
                if isinstance(widget,Gtk.TreeView): widget.get_model()[1][0]=False
                if isinstance(widget,Gtk.CheckButton): widget.set_active(True)
                if isinstance(widget,Gtk.Container):
                    for child in widget.get_children(): walk(child)
            walk(dialog)
            return Gtk.ResponseType.OK
        with patch.object(Gtk.Dialog,'run',run): selected,replace=page.choose_import_entries(page.value)
        self.assertEqual(selected,[page.value['document']['entries'][0]['entry_id']])
        self.assertTrue(replace)

    def test_managed_full_preview_relation_count_cancel_discards(self):
        page=self.managed_fixture(2,True)
        result=page.store.preview_import(lexicon.encode(page.value),replace=True)
        observed={'texts':[]}
        def run(dialog):
            def walk(widget):
                if isinstance(widget,Gtk.TreeView): observed['count']=len(widget.get_model())
                if isinstance(widget,Gtk.Label): observed['texts'].append(widget.get_text())
                if isinstance(widget,Gtk.Container):
                    for child in widget.get_children(): walk(child)
            walk(dialog)
            return Gtk.ResponseType.CANCEL
        with patch.object(Gtk.Dialog,'run',run): self.assertFalse(page.confirm_preview(result,replace=True))
        self.assertEqual(observed['count'],3)
        self.assertTrue(any('1 條關聯' in t for t in observed['texts']))
        self.assertTrue(any('全量覆蓋' in t for t in observed['texts']))
        with self.assertRaises(ValueError): page.store.approve(result['token'])

    def test_managed_replace_confirmation_removes_unselected_and_keeps_backup(self):
        page=self.managed_fixture(2)
        first=page.value['document']['entries'][0]['entry_id']
        result=page.store.preview_import(lexicon.encode(page.value),selected_ids=[first],replace=True)
        with patch.object(Gtk.Dialog,'run',return_value=Gtk.ResponseType.OK): self.assertTrue(page.confirm_preview(result,replace=True))
        self.assertEqual(len(page.value['document']['entries']),1)
        self.assertTrue(page.state['has_previous'])
        page.store.rollback(page.state['revision']); page.load()
        self.assertEqual(len(page.value['document']['entries']),2)

    def test_update_status_and_official_download_link(self):
        import check_update
        class ImmediateThread:
            def __init__(self,target,daemon): self.target=target
            def start(self): self.target()
        result={'tag':'ubuntu-v1.5.1','version':'1.5.1','update_available':True,
                'url':'https://github.com/edwardhome/chewing-kanata-lab/releases/tag/ubuntu-v1.5.1',
                'asset_url':'https://github.com/edwardhome/chewing-kanata-lab/releases/download/ubuntu-v1.5.1/test.tar.gz'}
        with patch.object(check_update,'check_latest_ubuntu_release',return_value=result), patch('ai_chewing_settings.threading.Thread',ImmediateThread), patch.object(GLib,'idle_add',side_effect=lambda f:f()):
            self.window.check_updates()
        self.assertIn('有新版',self.window.update_status.get_text())
        self.assertEqual(self.window.release_link.get_uri(),result['asset_url'])
        result.update(update_available=False,asset_url=None)
        with patch.object(check_update,'check_latest_ubuntu_release',return_value=result), patch('ai_chewing_settings.threading.Thread',ImmediateThread), patch.object(GLib,'idle_add',side_effect=lambda f:f()):
            self.window.check_updates()
        self.assertIn('已是最新',self.window.update_status.get_text())
        self.assertEqual(self.window.release_link.get_uri(),result['url'])

    def test_simplified_explicit_load_dirty_and_independent_apply(self):
        observed={}
        def save(backend,enabled,expected_current=None):
            observed.update(enabled=enabled,expected=expected_current)
            return enabled
        module=SimpleNamespace(get_default_simplified=lambda backend:False,set_default_simplified=save)
        with patch.dict(sys.modules,{'desktop_actions':module}):
            self.assertFalse(self.window.simplified_loaded)
            self.window.load_simplified()
            self.window.simplified_toggle.set_active(True)
            self.assertTrue(self.window.dirty())
            with self.assertRaises(ValueError): self.window.apply()
            self.assertFalse(self.backend.saved)
            self.window.save_simplified()
            self.assertEqual(observed,{'enabled':True,'expected':False})
            self.assertFalse(self.window.dirty())

    def test_simplified_external_conflict_preserves_draft(self):
        def fail(*args,**kwargs): raise ValueError('concurrent change')
        module=SimpleNamespace(get_default_simplified=lambda backend:False,set_default_simplified=fail)
        with patch.dict(sys.modules,{'desktop_actions':module}):
            self.window.load_simplified(); self.window.simplified_toggle.set_active(True)
            with self.assertRaises(ValueError): self.window.save_simplified()
            self.assertFalse(self.window.initial_simplified)
            self.assertTrue(self.window.dirty())

    def test_recovery_is_request_not_completion_or_reload(self):
        called=[]
        def request():
            called.append(True)
            return {'request_id':'synthetic','expires_in_seconds':30}
        with patch.dict(sys.modules,{'desktop_actions':SimpleNamespace(request_input_recovery=request)}):
            self.window.request_recovery()
        self.assertEqual(called,[True])
        self.assertIn('等待安全狀態',self.window.status.get_text())
        self.assertNotIn('已恢復',self.window.status.get_text())
        self.assertEqual(self.backend.reloads,0)

    def test_render_keyboard(self):
        self.engineering_fixture()
        self.managed_fixture(3,True)
        self.window.resize(920,620)
        self.window.show_all()
        from gi.repository import Gdk
        target=Path(os.environ['CKAI_SETTINGS_SCREENSHOT'])
        for page,name in ((1,'f-layer'),(4,'engineering'),(5,'managed')):
            self.window.notebook.set_current_page(page)
            self.assertEqual(self.window.notebook.get_nth_page(page).get_policy()[1], Gtk.PolicyType.ALWAYS)
            GLib.timeout_add(150, lambda: (Gtk.main_quit(), False)[1])
            Gtk.main()
            self.assertEqual(self.window.notebook.get_current_page(),page)
            self.assertEqual(self.window.get_window().get_scale_factor(),1)
            _,_,width,height=self.window.get_window().get_geometry()
            self.assertLessEqual(width,1366)
            self.assertLessEqual(height,768)
            footer=self.window.outer.get_children()[-1]
            position=footer.translate_coordinates(self.window,0,0)
            self.assertGreaterEqual(position[1],0)
            self.assertLessEqual(position[1]+footer.get_allocated_height(),height)
            pixbuf=Gdk.pixbuf_get_from_window(self.window.get_window(),0,0,width,height)
            output=target.with_name(target.stem+'-'+name+'.png')
            pixbuf.savev(str(output),'png',[],[])
            self.assertGreater(output.stat().st_size,1000)
            self.assertGreater(len(set(pixbuf.get_pixels())),32)
        # Preserve the older path for callers that already consume it.
        pixbuf.savev(str(target),'png',[],[])

    def test_app_binary_edit_saves_desktop_alias_together(self):
        import app_rules
        existing=next(x for x in self.window.rules['rules'] if x['app_id']=='ptyxis')
        apps=[{'app_id':'org.gnome.ptyxis','display_name':'Terminal','executable':'ptyxis','desktop_file':'synthetic.desktop','running':True}]
        def choose(dialog):
            dialog.mode_combo.set_active_id('bopomofo')
            return Gtk.ResponseType.OK
        with patch.object(app_rules,'list_applications',return_value=apps),patch.object(Gtk.Dialog,'run',choose):
            self.window.add_app(existing)
        self.window.apply()
        saved=store.load_json(app_rules.config_path(),{})[0]
        modes={r['app_id']:r['mode'] for r in saved['rules']}
        self.assertEqual(modes['ptyxis'],'bopomofo')
        self.assertEqual(modes['org.gnome.ptyxis'],'bopomofo')

    def test_app_remove_removes_whole_identity_group(self):
        row=next(i for i,r in enumerate(self.window.app_model) if r[1]=='ptyxis')
        self.window.app_tree.get_selection().select_path(row)
        self.window.remove_app()
        ids={r['app_id'] for r in self.window.rules['rules']}
        self.assertNotIn('ptyxis',ids)
        self.assertNotIn('org.gnome.ptyxis',ids)
        self.assertIn('org.gnome.nautilus',ids)

    def test_app_page_toggle_shares_native_setting(self):
        self.window.app_rules_toggle.set_active(False)
        self.assertEqual(self.window.fields['EnableAppInputRules'][0](),'False')
        self.window.apply()
        self.assertEqual(self.backend.saved[-1]['EnableAppInputRules'],'False')
        self.window.fields['EnableAppInputRules'][1]('True')
        self.assertTrue(self.window.app_rules_toggle.get_active())

    def test_app_alias_conflict_is_visible_without_implicit_rewrite(self):
        self.window.rules={'version':1,'rules':[
            {'app_id':'ptyxis','display_name':'Terminal','mode':'bopomofo'},
            {'app_id':'org.gnome.ptyxis','display_name':'Terminal','mode':'english'}]}
        self.window.refresh_apps()
        self.assertEqual(len(self.window.app_model),1)
        self.assertIn('不一致',self.window.app_model[0][2])
        self.assertEqual(self.window.rules['rules'][1]['mode'],'english')


    def app_picker_fixture(self):
        return [
            {'app_id':'com.mitchellh.ghostty','display_name':'Ghostty','executable':'ghostty','desktop_file':'ghostty.desktop','running':True,'categories':['TerminalEmulator']},
            {'app_id':'org.gnome.ptyxis','display_name':'Terminal','executable':'ptyxis','desktop_file':'ptyxis.desktop','running':False,'categories':['TerminalEmulator']},
            {'app_id':'org.gnome.nautilus','display_name':'Files','executable':'nautilus','desktop_file':'files.desktop','running':False,'categories':['FileManager']},
            {'app_id':'systemd','display_name':'systemd','executable':'systemd','desktop_file':'','running':True}]

    def test_terminal_picker_search_and_confirm(self):
        import app_rules
        def choose(dialog):
            self.assertEqual(len(dialog.application_filter),2)
            self.assertEqual(dialog.app_id_entry.get_text(),'com.mitchellh.ghostty')
            dialog.application_search.set_text('終端機 Ghostty')
            self.assertEqual(len(dialog.application_filter),1)
            dialog.application_tree.get_selection().select_path(0)
            dialog.mode_combo.set_active_id('bopomofo')
            return Gtk.ResponseType.OK
        with patch.object(app_rules,'list_applications',return_value=self.app_picker_fixture()),patch.object(Gtk.Dialog,'run',choose):
            self.window.add_app(category='terminal')
        modes={r['app_id']:r['mode'] for r in self.window.rules['rules']}
        self.assertEqual(modes['ghostty'],'bopomofo')
        self.assertEqual(modes['com.mitchellh.ghostty'],'bopomofo')
        self.assertFalse((store.config_dir()/'app-rules.json').exists())

    def test_files_picker_search_and_save(self):
        import app_rules
        def choose(dialog):
            self.assertEqual(len(dialog.application_filter),1)
            dialog.application_search.set_text('檔案總管')
            self.assertEqual(len(dialog.application_filter),1)
            self.assertEqual(dialog.app_id_entry.get_text(),'org.gnome.nautilus')
            dialog.mode_combo.set_active_id('bopomofo')
            return Gtk.ResponseType.OK
        with patch.object(app_rules,'list_applications',return_value=self.app_picker_fixture()),patch.object(Gtk.Dialog,'run',choose):
            self.window.add_app(category='files')
        self.window.apply()
        modes={r['app_id']:r['mode'] for r in store.load_json(app_rules.config_path(),{})[0]['rules']}
        self.assertEqual(modes['nautilus'],'bopomofo')
        self.assertEqual(modes['org.gnome.nautilus'],'bopomofo')

    def test_app_picker_cancel_preserves_document_and_excludes_services(self):
        import app_rules
        original=copy.deepcopy(self.window.rules)
        def cancel(dialog):
            self.assertEqual(len(dialog.application_filter),3)
            dialog.application_search.set_text('檔案')
            self.assertEqual(len(dialog.application_filter),1)
            return Gtk.ResponseType.CANCEL
        with patch.object(app_rules,'list_applications',return_value=self.app_picker_fixture()),patch.object(Gtk.Dialog,'run',cancel):
            self.window.add_app()
        self.assertEqual(self.window.rules,original)
        self.assertFalse((store.config_dir()/'app-rules.json').exists())

    def test_app_toggle_respects_caps_priority(self):
        backend=FakeController()
        backend.values['EnableCapsLock']='False'
        backend.schema[0][1].append(['EnableCapsLock','Boolean','Caps','False',{}])
        other=Preferences(backend)
        self.addCleanup(other.destroy)
        self.assertTrue(other.app_rules_toggle.get_sensitive())
        other.fields['EnableCapsLock'][1]('True')
        self.assertFalse(other.app_rules_toggle.get_sensitive())
        other.fields['EnableCapsLock'][1]('False')
        self.assertTrue(other.app_rules_toggle.get_sensitive())


if __name__=='__main__': unittest.main(verbosity=2)
