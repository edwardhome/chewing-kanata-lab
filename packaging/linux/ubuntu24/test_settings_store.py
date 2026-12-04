#!/usr/bin/env python3
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import multiprocessing
sys.path.insert(0, str(Path(__file__).parent / 'resources'))
import settings_store as store

def concurrent_save(path, expected, value, start, results):
    start.wait()
    try:
        store.save_json(path, {'74': value}, expected)
        results.put('saved')
    except ValueError:
        results.put('conflict')


class SettingsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='settings-store-')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'f-layer.json'
        self.defaults = [{'key': 74, 'label': 'J', 'output': '5'}]

    def test_explicit_save_preserves_old_bytes(self):
        old=b'{"74":"5"}\n'
        self.path.write_bytes(old)
        value, revision=store.load_json(self.path,{})
        new, backup=store.save_json(self.path,{'74':'λ'},revision)
        self.assertEqual(Path(backup).read_bytes(),old)
        self.assertEqual(store.load_json(self.path,{})[0],{'74':'λ'})

    def test_concurrent_edit_rejected(self):
        self.path.write_text('{}')
        _, revision=store.load_json(self.path,{})
        self.path.write_text('{"74":"x"}')
        with self.assertRaises(ValueError): store.save_json(self.path,{},revision)
        self.assertEqual(self.path.read_text(),'{"74":"x"}')

    def test_symlink_preserved(self):
        other=self.path.with_name('other')
        other.write_text('{}')
        self.path.symlink_to(other)
        with self.assertRaises(ValueError): store.load_json(self.path,{})
        with self.assertRaises(ValueError): store.save_json(self.path,{},None)
        self.assertEqual(other.read_text(),'{}')

    def test_invalid_existing_json_preserved(self):
        self.path.write_text('{invalid')
        with self.assertRaises(ValueError): store.load_json(self.path,{})
        self.assertEqual(self.path.read_text(),'{invalid')

    def test_f_scalar_and_reserved_keys(self):
        for value in ['', 'λ', '5', ' ']: store.validate_mappings({'74':value},self.defaults)
        for values in [{'74':'xx'},{'74':'\n'},{'74':'\x7f'},{'74':'\ud800'},{'70':'5'},{'74':3}]:
            with self.assertRaises(ValueError): store.validate_mappings(values,self.defaults)

    def test_new_file_explicit_blank_is_preserved(self):
        rev,backup=store.save_json(self.path,{'74':''},None)
        self.assertIsNone(backup)
        self.assertEqual(store.load_json(self.path,{})[0],{'74':''})

    def test_size_limit(self):
        self.path.write_bytes(b'x'*(store.MAX_BYTES+1))
        with self.assertRaises(ValueError): store.load_json(self.path,{})

    def test_engineering_ids_and_fields(self):
        term={'id':'test','category':'user','annotation':'測試','aliases':['test'],'outputs':['testing']}
        store.validate_engineering({'version':1,'terms':[term]})
        for doc in [{'version':1,'terms':[term,term]}, {'version':1,'terms':[dict(term,outputs=[])]}, {'version':1,'terms':[dict(term,aliases=['\n'])]}]:
            with self.assertRaises(ValueError): store.validate_engineering(doc)


    def test_parallel_writers_preserve_one_winner(self):
        self.path.write_text('{}')
        expected=store.revision(b'{}')
        start=multiprocessing.Event()
        results=multiprocessing.Queue()
        children=[multiprocessing.Process(target=concurrent_save,args=(self.path,expected,value,start,results)) for value in ('x','y')]
        for child in children: child.start()
        start.set()
        for child in children:
            child.join(5)
            self.assertFalse(child.is_alive())
            self.assertEqual(child.exitcode,0)
        self.assertEqual(sorted(results.get(timeout=1) for _ in children),['conflict','saved'])
        self.assertIn(store.load_json(self.path,{})[0]['74'],('x','y'))

    def test_export_failure_preserves_existing_file(self):
        self.path.write_bytes(b'original export')
        with patch.object(store.os,'replace',side_effect=OSError('synthetic write failure')):
            with self.assertRaises(OSError): store.export_bytes(self.path,b'new export')
        self.assertEqual(self.path.read_bytes(),b'original export')

    def test_rollback_refuses_later_edit(self):
        self.path.write_bytes(b'newer external edit')
        with self.assertRaises(ValueError):
            store.restore_bytes(self.path,b'original',store.revision(b'our write'))
        self.assertEqual(self.path.read_bytes(),b'newer external edit')

    def test_export_retains_exact_backup(self):
        self.path.write_bytes(b'old export')
        backup=store.export_bytes(self.path,b'new export')
        self.assertEqual(Path(backup).read_bytes(),b'old export')
        self.assertEqual(self.path.read_bytes(),b'new export')

if __name__=='__main__': unittest.main(verbosity=2)
