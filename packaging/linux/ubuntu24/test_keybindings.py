#!/usr/bin/env python3
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0, str(Path(__file__).parent / "resources"))
spec=importlib.util.spec_from_file_location('keybindings',Path(__file__).parent/'resources/keybindings.py')
k=importlib.util.module_from_spec(spec);spec.loader.exec_module(k)
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'keys.json'
    def tearDown(self): self.temp.cleanup()
    def test_missing_defaults_are_not_written(self):
        self.assertEqual(len(k.load_document(self.path)['bindings']),2);self.assertFalse(self.path.exists())
    def test_all_actions_and_backup(self):
        for action in k.ACTIONS:
            doc={'version':1,'bindings':[{'key':'Ctrl+F10','action':action,'param':'測試' if action=='text' else ''}]}
            old=self.path.read_bytes() if self.path.exists() else None
            backup=k.save_document(doc,self.path)
            self.assertEqual(k.load_document(self.path),doc)
            if old is not None:self.assertEqual(Path(backup).read_bytes(),old)
    def test_empty_user_document(self):
        k.save_document({'version':1,'bindings':[]},self.path);self.assertEqual(k.load_document(self.path)['bindings'],[])
    def test_bad_document_is_preserved(self):
        self.path.write_text('{invalid')
        with self.assertRaises(ValueError):k.save_document(k.DEFAULTS,self.path)
        self.assertEqual(self.path.read_text(),'{invalid')
    def test_duplicate_alias_key_is_rejected(self):
        doc={'version':1,'bindings':[{'key':key,'action':'text','param':'x'} for key in ['Ctrl+F1','Control+F1']]}
        with self.assertRaises(ValueError):k.save_document(doc,self.path)
    def test_invalid_modifier_only_and_unknown_actions(self):
        for key in ['Ctrl','Shift+garbage','a+b','Ctrl+']:
            with self.assertRaises(ValueError):k.normalize_key(key)
        with self.assertRaises(ValueError):k.save_document({'version':1,'bindings':[{'key':'Ctrl+F1','action':'run_shell','param':''}]},self.path)
    def test_symlink_and_oversized_file(self):
        target=self.path.with_name('target');target.write_text(json.dumps(k.DEFAULTS));self.path.symlink_to(target)
        with self.assertRaises(ValueError):k.save_document(k.DEFAULTS,self.path)
        self.path.unlink();self.path.write_bytes(b' ' * 65537)
        with self.assertRaises(ValueError):k.load_document(self.path)
if __name__=='__main__':unittest.main(verbosity=2)
