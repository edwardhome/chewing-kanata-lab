#!/usr/bin/env python3
"""Run with TMPDIR under the Project tree; never touches live user settings."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0, str(Path(__file__).parent / "resources"))
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('app_rules', Path(__file__).parent / 'resources/app_rules.py')
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)


class AppRulesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / 'config/app-rules.json'

    def tearDown(self):
        self.temp.cleanup()

    def test_defaults_only_when_missing(self):
        doc = rules.load_document(self.path)
        self.assertEqual({r['mode'] for r in doc['rules']}, {'english'})
        self.assertIn('org.gnome.ptyxis', [r['app_id'] for r in doc['rules']])
        self.assertIn('org.gnome.nautilus', [r['app_id'] for r in doc['rules']])
        self.assertFalse(self.path.exists())

    def test_empty_document_overrides_defaults(self):
        doc = {'version': 1, 'rules': []}
        rules.save_document(doc, self.path)
        self.assertEqual(rules.load_document(self.path), doc)

    def test_add_update_and_backup_preserve_others(self):
        rules.save_document({'version': 1, 'rules': [], 'extra': 'preserve'}, self.path)
        rules.set_rule('/usr/bin/Code', 'english', 'Editor', self.path)
        old = self.path.read_bytes()
        backup = rules.set_rule('firefox', 'bopomofo', 'Browser', self.path)
        self.assertEqual(Path(backup).read_bytes(), old)
        rules.set_rule('CODE', 'bopomofo', path=self.path)
        doc = rules.load_document(self.path)
        self.assertEqual(doc['extra'], 'preserve')
        self.assertEqual(doc['rules'][0], {'app_id': 'code', 'display_name': 'Editor', 'mode': 'bopomofo'})
        self.assertEqual(doc['rules'][1]['app_id'], 'firefox')

    def test_remove_one_rule_preserves_others(self):
        before = rules.load_document(self.path)
        rules.remove_rule('ORG.GNOME.Ptyxis.desktop', self.path)
        after = rules.load_document(self.path)
        self.assertEqual(len(after['rules']), len(before['rules']) - 1)
        self.assertIn('ptyxis', [r['app_id'] for r in after['rules']])

    def test_malformed_user_data_is_not_replaced(self):
        self.path.parent.mkdir()
        self.path.write_text('{broken')
        with self.assertRaises(ValueError):
            rules.set_rule('code', 'english', path=self.path)
        self.assertEqual(self.path.read_text(), '{broken')

    def test_symlink_is_not_modified(self):
        target = self.root / 'original.json'
        target.write_text('{"version":1,"rules":[]}')
        self.path.parent.mkdir()
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            rules.set_rule('code', 'english', path=self.path)
        self.assertEqual(target.read_text(), '{"version":1,"rules":[]}')

    def test_invalid_ids_modes_and_duplicates_rejected(self):
        for app_id in ['', '../bad', 'bad\nname']:
            with self.assertRaises(ValueError):
                rules.set_rule(app_id, 'english', path=self.path)
        with self.assertRaises(ValueError):
            rules.set_rule('code', 'auto', path=self.path)
        dup = {'version': 1, 'rules': [{'app_id': x, 'display_name': x, 'mode': 'english'} for x in ['code', '/usr/bin/CODE']]}
        with self.assertRaises(ValueError):
            rules.save_document(dup, self.path)
        self.assertFalse(self.path.exists())

    def test_oversized_file_rejected(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b' ' * (rules.MAX_BYTES + 1))
        with self.assertRaises(ValueError):
            rules.load_document(self.path)

    def test_app_listing_does_not_execute_desktop_commands(self):
        apps = self.root / 'applications'
        apps.mkdir()
        (apps / 'org.gnome.Ptyxis.desktop').write_text('[Desktop Entry]\nType=Application\nName=Ptyxis\nName[zh_TW]=終端機\nExec=/usr/bin/ptyxis --new-window %U\n')
        (apps / 'hidden.desktop').write_text('[Desktop Entry]\nType=Application\nName=Hidden\nHidden=true\nExec=touch should-not-run\n')
        with patch.object(rules, 'running_programs', return_value={'ptyxis', 'custom-app'}):
            result = rules.list_applications(directories=[apps])
        self.assertEqual(len(result), 2)
        by_id = {r['app_id']: r for r in result}
        self.assertTrue(by_id['org.gnome.ptyxis']['running'])
        self.assertEqual(by_id['org.gnome.ptyxis']['display_name'], '終端機')
        self.assertEqual(by_id['custom-app']['desktop_file'], '')
        self.assertFalse((self.root / 'should-not-run').exists())

    def test_running_programs_reads_comm_only(self):
        proc = self.root / 'proc'
        process = proc / '123'
        process.mkdir(parents=True)
        (process / 'comm').write_text('ptyxis\n')
        (process / 'cmdline').write_text('not needed')
        self.assertEqual(rules.running_programs(proc), {'ptyxis'})


if __name__ == '__main__':
    unittest.main(verbosity=2)
