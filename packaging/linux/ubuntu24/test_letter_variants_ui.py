#!/usr/bin/env python3
"""Real GTK dialogs on private Xvfb, with a fake Fcitx controller and isolated XDG."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'resources'))
from ai_chewing_settings import Preferences, Gtk, GLib
from gi.repository import Gdk
import letter_variants as variants
import settings_store as store
from test_settings_ui import FakeController


class LetterVariantsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get('CKAI_SETTINGS_TEST_ISOLATED') or not os.environ.get('TMPDIR'):
            raise RuntimeError('Explicit private Xvfb/XDG test environment required')

    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='letter-gtk-',dir=os.environ['TMPDIR'])
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        env=patch.dict(os.environ,{'XDG_CONFIG_HOME':str(self.root/'config'),'XDG_DATA_HOME':str(self.root/'data')})
        env.start(); self.addCleanup(env.stop)
        self.backend=FakeController()
        self.window=Preferences(self.backend)
        self.addCleanup(self.window.destroy)
        self.page=self.window.letter_variants_page

    def dialog(self, action, inspect=None, response=Gtk.ResponseType.OK):
        errors=[]
        def answer():
            dialog=next(d for d in Gtk.Window.list_toplevels() if isinstance(d,Gtk.Dialog) and d.get_visible())
            try:
                if inspect: inspect(dialog)
            except BaseException as error:
                errors.append(error)
            dialog.response(Gtk.ResponseType.CANCEL if errors else response)
            return False
        GLib.timeout_add(30,answer)
        action()
        if errors: raise errors[0]

    def candidate(self, action, value, response=Gtk.ResponseType.OK):
        self.dialog(action,lambda d:d.candidate_entry.set_text(value),response)

    def select(self,index):
        self.page.tree.get_selection().select_path(index+1)

    def stage(self,values):
        doc=copy.deepcopy(self.page.document);doc['letters'][self.page.letter()]=values
        self.page.stage(doc)

    def test_page_app_index_and_all_26_letter_choices(self):
        self.assertEqual(self.window.notebook.get_tab_label_text(self.window.notebook.get_nth_page(2)),'應用程式')
        self.assertEqual(self.page.page_index,self.window.notebook.get_n_pages()-1)
        self.assertEqual(len(self.page.selector.get_model()),26)
        self.assertEqual(self.page.model[0][0],-1)
        self.assertFalse(self.page.dirty())
        self.assertFalse(variants.config_path().exists())

    def test_engineering_shortcut_opens_letter_page(self):
        def descendants(widget):
            yield widget
            if isinstance(widget,Gtk.Container):
                for child in widget.get_children():yield from descendants(child)
        button=next(w for w in descendants(self.window) if isinstance(w,Gtk.Button) and w.get_label()=='管理單字母候選（A–Z）')
        self.window.show_all();button.clicked()
        self.assertEqual(self.window.notebook.get_current_page(),self.page.page_index)

    def test_add_edit_move_remove_draft_without_disk_writes(self):
        self.stage(['a','Å'])
        self.candidate(self.page.add,'α')
        self.assertEqual(self.page.document['letters']['a'],['a','Å','α'])
        self.select(2);self.page.move(-1)
        self.assertEqual(self.page.document['letters']['a'],['a','α','Å'])
        self.candidate(self.page.edit,'Α')
        self.assertEqual(self.page.document['letters']['a'],['a','Α','Å'])
        self.page.remove()
        self.assertEqual(self.page.document['letters']['a'],['a','Å'])
        self.assertTrue(self.window.dirty())
        self.assertFalse(variants.config_path().exists())

    def test_candidate_dialog_cancel_preserves_draft(self):
        before=copy.deepcopy(self.page.document)
        self.candidate(self.page.add,'Ω',Gtk.ResponseType.CANCEL)
        self.assertEqual(self.page.document,before)
        self.assertFalse(self.page.dirty())

    def test_invalid_and_duplicate_candidate_leave_draft_unchanged(self):
        self.stage(['a','α']);before=copy.deepcopy(self.page.document)
        with self.assertRaises(ValueError):self.candidate(self.page.add,'a')
        with self.assertRaises(ValueError):self.candidate(self.page.add,'a b')
        self.assertEqual(self.page.document,before)

    def test_original_row_is_not_editable_removable_or_movable(self):
        before=copy.deepcopy(self.page.document)
        self.page.tree.get_selection().select_path(0)
        for action in (self.page.edit,self.page.remove,lambda:self.page.move(1)):
            with self.assertRaisesRegex(ValueError,'原輸入'):action()
        self.assertEqual(self.page.document,before)

    def test_first_last_move_boundaries_and_empty_letter(self):
        self.stage(['a','α'])
        self.select(0);self.page.move(-1)
        self.assertEqual(self.page.document['letters']['a'],['a','α'])
        self.select(1);self.page.move(1);self.page.remove()
        self.select(0);self.page.remove()
        self.assertEqual(self.page.document['letters']['a'],[])
        self.assertEqual(len(self.page.model),1)
        self.assertEqual(self.page.model[0][0],-1)

    def test_64_candidate_limit_prevents_opening_extra_dialog(self):
        self.stage([chr(0x400+i) for i in range(64)])
        with self.assertRaisesRegex(ValueError,'64'):self.page.add()
        self.assertEqual(len(self.page.document['letters']['a']),64)

    def test_switch_letter_retains_each_independent_order(self):
        self.stage(['α','a'])
        self.page.selector.set_active_id('l')
        self.stage(['Λ','λ','l'])
        self.page.selector.set_active_id('a')
        self.assertEqual([r[2] for r in list(self.page.model)[1:]],['α','a'])
        self.assertEqual(self.page.document['letters']['l'],['Λ','λ','l'])

    def test_unicode_names_distinguish_similar_shapes(self):
        self.stage(['A','Α','μ','µ'])
        descriptions=[row[3] for row in list(self.page.model)[1:]]
        for actual,wanted in zip(descriptions,['U+0041 LATIN','U+0391 GREEK','U+03BC GREEK','U+00B5 MICRO']):
            self.assertIn(wanted,actual)
        self.assertEqual(self.page.tree.get_tooltip_column(),3)

    def test_enabled_is_draft_until_dedicated_save(self):
        self.page.enabled.set_active(False)
        self.assertFalse(self.page.document['enabled'])
        self.assertTrue(self.window.dirty())
        self.assertFalse(variants.config_path().exists())
        self.page.save()
        self.assertFalse(variants.decode(variants.config_path().read_bytes())['enabled'])
        self.assertEqual(self.backend.reloads,1)
        self.assertFalse(self.backend.saved)
        self.assertFalse(self.page.dirty())

    def test_global_apply_does_not_save_letter_draft(self):
        self.page.enabled.set_active(False)
        self.window.apply()
        self.assertFalse(variants.config_path().exists())
        self.assertTrue(self.page.dirty())
        self.assertTrue(self.window.dirty())
        self.assertEqual(self.backend.reloads,0)

    def test_save_persists_order_and_reopening_restores_it(self):
        self.stage(['α','Å','a'])
        self.page.save()
        reopened=Preferences(self.backend);self.addCleanup(reopened.destroy)
        self.assertEqual(reopened.letter_variants_page.document['letters']['a'],['α','Å','a'])
        self.assertFalse(reopened.letter_variants_page.dirty())

    def test_save_conflict_preserves_external_file_and_draft(self):
        self.page.save()
        external=copy.deepcopy(self.page.document);external['letters']['a']=['Ā']
        path=variants.config_path();path.write_bytes(variants.encode(external))
        self.stage(['α'])
        with self.assertRaisesRegex(ValueError,'其他視窗'):self.page.save()
        self.assertEqual(variants.decode(path.read_bytes()),external)
        self.assertEqual(self.page.document['letters']['a'],['α'])
        self.assertTrue(self.page.dirty())

    def test_reload_failure_reports_saved_file_and_clean_revision(self):
        self.stage(['α'])
        def fail():raise RuntimeError('synthetic reload failure')
        self.backend.reload=fail
        with self.assertRaisesRegex(ValueError,'已儲存'):self.page.save()
        self.assertEqual(variants.decode(variants.config_path().read_bytes())['letters']['a'],['α'])
        self.assertFalse(self.page.dirty())
        self.assertEqual(self.page.revision,store.revision(variants.config_path().read_bytes()))

    def test_invalid_file_is_page_error_and_global_settings_still_work(self):
        path=variants.config_path();path.parent.mkdir(parents=True);path.write_bytes(b'{broken')
        window=Preferences(self.backend);self.addCleanup(window.destroy)
        page=window.letter_variants_page
        self.assertIsNone(page.document)
        self.assertIn('原檔保留',page.info.get_text())
        self.assertFalse(page.save_button.get_sensitive())
        self.assertFalse(window.dirty())
        window.fields['FHoldDelayMs'][1]('200');window.apply()
        self.assertEqual(self.backend.saved[-1]['FHoldDelayMs'],'200')
        self.assertEqual(path.read_bytes(),b'{broken')

    def test_invalid_file_repair_requires_reset_confirm_and_save(self):
        path=variants.config_path();path.parent.mkdir(parents=True);raw=b'{broken';path.write_bytes(raw)
        self.page.load()
        self.dialog(self.page.reset_all,response=Gtk.ResponseType.CANCEL)
        self.assertIsNone(self.page.document)
        self.dialog(self.page.reset_all)
        self.assertEqual(path.read_bytes(),raw)
        self.assertTrue(self.page.dirty())
        self.page.save()
        backups=list(path.parent.glob('letter-variants.json.backup-*'))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_bytes(),raw)
        self.assertIsNone(self.page.load_error)

    def test_symlink_error_blocks_reset_and_save_without_app_crash(self):
        target=self.root/'target.json';target.write_text('preserve')
        path=variants.config_path();path.parent.mkdir(parents=True);path.symlink_to(target)
        self.page.load()
        self.assertFalse(self.page.can_replace)
        with self.assertRaises(ValueError):self.page.reset_all()
        self.assertEqual(target.read_text(),'preserve')
        self.assertFalse(self.page.save_button.get_sensitive())

    def test_reset_one_letter_preserves_other_letters_and_enabled(self):
        self.stage(['α'])
        self.page.enabled.set_active(False)
        self.page.document['letters']['l']=['Λ']
        self.dialog(self.page.reset_letter,response=Gtk.ResponseType.CANCEL)
        self.assertEqual(self.page.document['letters']['a'],['α'])
        self.dialog(self.page.reset_letter)
        self.assertEqual(self.page.document['letters']['a'],variants.load_defaults()['letters']['a'])
        self.assertEqual(self.page.document['letters']['l'],['Λ'])
        self.assertFalse(self.page.document['enabled'])
        self.assertFalse(variants.config_path().exists())

    def test_reset_all_restores_default_draft_only(self):
        self.stage(['α']);self.page.enabled.set_active(False)
        self.dialog(self.page.reset_all)
        self.assertEqual(self.page.document,variants.load_defaults())
        self.assertFalse(variants.config_path().exists())

    def test_import_preview_cancel_and_confirm_are_not_save(self):
        imported=copy.deepcopy(self.page.document);imported['enabled']=False;imported['letters']['a']=['α','Å']
        path=self.root/'import.json';path.write_bytes(variants.encode(imported))
        before=copy.deepcopy(self.page.document)
        def inspect(dialog):
            self.assertEqual(dialog.preview_document,imported)
            self.assertGreater(len(dialog.preview_model),26)
        with patch.object(self.window,'choose_file',return_value=str(path)):
            self.dialog(self.page.import_file,inspect,Gtk.ResponseType.CANCEL)
            self.assertEqual(self.page.document,before)
            self.dialog(self.page.import_file,inspect)
        self.assertEqual(self.page.document,imported)
        self.assertFalse(variants.config_path().exists())
        self.assertEqual(self.backend.reloads,0)
        self.page.save()
        self.assertEqual(variants.decode(variants.config_path().read_bytes()),imported)

    def test_invalid_import_preserves_draft(self):
        before=copy.deepcopy(self.page.document)
        path=self.root/'bad.json';path.write_text('{}')
        with patch.object(self.window,'choose_file',return_value=str(path)):
            with self.assertRaises(ValueError):self.page.import_file()
        self.assertEqual(self.page.document,before)

    def test_export_preview_preserves_destination_until_confirm(self):
        self.stage(['α','Å'])
        path=self.root/'export.json';path.write_bytes(b'previous export')
        with patch.object(self.window,'choose_file',return_value=str(path)) as choose:
            self.dialog(self.page.export_file,response=Gtk.ResponseType.CANCEL)
            choose.assert_not_called()
            self.assertEqual(path.read_bytes(),b'previous export')
            self.dialog(self.page.export_file)
        self.assertEqual(variants.decode(path.read_bytes()),self.page.document)
        self.assertEqual(next(self.root.glob('export.json.backup-*')).read_bytes(),b'previous export')
        self.assertFalse(variants.config_path().exists())
        self.assertTrue(self.page.dirty())

    def test_reload_cancel_retains_draft_then_confirm_restores_file(self):
        self.page.save()
        saved=copy.deepcopy(self.page.document);self.stage(['α'])
        self.dialog(self.page.reload,response=Gtk.ResponseType.CANCEL)
        self.assertEqual(self.page.document['letters']['a'],['α'])
        self.dialog(self.page.reload)
        self.assertEqual(self.page.document,saved)
        self.assertFalse(self.page.dirty())

    def test_dirty_letter_draft_prevents_close_without_confirmation(self):
        self.window.show_all();self.stage(['α'])
        with patch.object(self.window,'confirm_discard',return_value=False) as confirm:
            self.window.close()
            while Gtk.events_pending():Gtk.main_iteration_do(False)
        confirm.assert_called_once()
        self.assertFalse(self.window.closed)

    def test_private_screenshot_controls_and_unicode_are_visible(self):
        self.window.show_all()
        self.window.notebook.set_current_page(self.page.page_index)
        self.page.selector.set_active_id('a')
        for _ in range(4):
            while Gtk.events_pending():Gtk.main_iteration_do(False)
            time.sleep(.025)
        width,height=self.window.get_size()
        self.assertLessEqual(width,1366);self.assertLessEqual(height,768)
        self.assertTrue(self.page.save_button.get_visible())
        output=os.environ.get('CKAI_LETTER_SCREENSHOT')
        if output:
            Gdk.pixbuf_get_from_window(self.window.get_window(),0,0,width,height).savev(output,'png',[],[])


if __name__ == '__main__':
    unittest.main(verbosity=2)
