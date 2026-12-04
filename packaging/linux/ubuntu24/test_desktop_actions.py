#!/usr/bin/env python3
"""Synthetic storage and D-Bus payload checks; never touches a desktop profile."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
sys.path.insert(0, str(Path(__file__).parent/"resources"))
import desktop_actions as actions

class Backend:
    def __init__(self):
        self.values={"EnabledIM":{"0":"pinyin","1":"rime"},"Hotkey":{"0":"Control+Shift+F"},
                     "Engine":"OpenCC","OpenCCS2TProfile":"custom-s2t","OpenCCT2SProfile":"custom-t2s"}
    def call(self, method, arguments):
        args=arguments.unpack()
        if method=="GetConfig":
            assert args[0]==actions.CHTTRANS_URI
            return copy.deepcopy((self.values, []))
        if method=="SetConfig":
            assert arguments.get_type_string()=="(sv)" and args[0]==actions.CHTTRANS_URI
            self.values=copy.deepcopy(args[1])
            return []
        raise AssertionError(method)

class DesktopActionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"])
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"config"
    def test_request_is_atomic_private_and_short_lived(self):
        result=actions.request_input_recovery(self.root)
        path=self.root/"input-recovery.json"
        value=json.loads(path.read_text())
        self.assertEqual(value["request_id"],result["request_id"])
        self.assertEqual(len(value["request_id"]),32)
        self.assertEqual(result["expires_in_seconds"],30)
        self.assertLess(abs(value["created_at_ms"]-time.time_ns()//1_000_000),1000)
        self.assertEqual(path.stat().st_mode&0o777,0o600)
        second=actions.request_input_recovery(self.root)
        self.assertNotEqual(second["request_id"],result["request_id"])
    def test_request_preserves_symlink(self):
        self.root.mkdir()
        sentinel=Path(self.tmp.name)/"sentinel";sentinel.write_text("preserved")
        (self.root/"input-recovery.json").symlink_to(sentinel)
        with self.assertRaises(ValueError):actions.request_input_recovery(self.root)
        self.assertEqual(sentinel.read_text(),"preserved")
    def test_request_rejects_relative_root(self):
        with self.assertRaises(ValueError):actions.request_input_recovery("relative")
    def test_simplified_preserves_other_methods_and_profile(self):
        backend=Backend();before=copy.deepcopy(backend.values)
        self.assertFalse(actions.get_default_simplified(backend))
        self.assertTrue(actions.set_default_simplified(backend,True,False))
        self.assertEqual(list(backend.values["EnabledIM"].values()),["pinyin","rime","ai-chewing"])
        self.assertFalse(actions.set_default_simplified(backend,False,True))
        self.assertEqual(backend.values,before)
    def test_simplified_conflict_preserves_external_change(self):
        backend=Backend();backend.values["EnabledIM"]["2"]="ai-chewing";before=copy.deepcopy(backend.values)
        with self.assertRaises(ValueError):actions.set_default_simplified(backend,False,False)
        self.assertEqual(backend.values,before)
    def test_empty_enabled_list_roundtrip(self):
        backend=Backend();backend.values["EnabledIM"]=""
        actions.set_default_simplified(backend,True)
        actions.set_default_simplified(backend,False)
        self.assertEqual(backend.values["EnabledIM"],"")
    def test_unknown_enabled_format_is_not_overwritten(self):
        backend=Backend();backend.values["EnabledIM"]="unknown";before=copy.deepcopy(backend.values)
        with self.assertRaises(ValueError):actions.set_default_simplified(backend,True)
        self.assertEqual(backend.values,before)

if __name__=="__main__":unittest.main(verbosity=2)
