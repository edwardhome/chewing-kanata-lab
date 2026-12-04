#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import copy
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
import ai_chewing_lexicon as lex

FIXTURES = Path(__file__).resolve().parents[3] / "tests/shared-lexicon/fixtures"

def term(reading="testkey", text="TestOutput", **kwargs):
    result = dict(term_type="technical_alias", reading=reading, text=text, annotation="合成測試", alias="", alias_reading="")
    result.update(kwargs); return result

class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "managed"
        self.store = lex.ManagedLexiconStore(self.root)
    def tearDown(self): self.temp.cleanup()
    def add(self, edit=None):
        return self.store.approve(self.store.preview_edit(edit or term())["token"])
    def test_01_windows_id_fixtures(self):
        for item in json.loads((FIXTURES / "identities.json").read_text()):
            self.assertEqual(lex.entry_id(item["term_type"], item["reading"], item["text"]), item["entry_id"])
    def test_02_windows_valid_fixture(self):
        value = lex.decode((FIXTURES / "valid-v1.json").read_bytes())
        self.assertGreater(len(value["document"]["entries"]), 0)
        self.assertEqual(lex.decode(lex.encode(value)), value)
    def test_03_windows_negative_fixtures(self):
        for case in json.loads((FIXTURES / "agy-negative-cases.json").read_text()):
            with self.subTest(case=case["name"]), self.assertRaises(lex.LexiconError):
                lex.decode(case["json"].encode())
    def test_04_preview_no_side_effect(self):
        preview = self.store.preview_edit(term())
        self.assertFalse(self.root.exists())
        self.store.discard(preview["token"])
        with self.assertRaises(lex.LexiconError): self.store.approve(preview["token"])
        self.assertFalse(self.root.exists())
    def test_05_approve_once(self):
        preview = self.store.preview_edit(term()); self.store.approve(preview["token"])
        with self.assertRaises(lex.LexiconError): self.store.approve(preview["token"])
        self.assertEqual(self.store.status()["count"], 1)
    def test_06_cross_instance_tokens_rejected(self):
        p = self.store.preview_edit(term())
        with self.assertRaises(lex.LexiconError): lex.ManagedLexiconStore(self.root).approve(p["token"])
    def test_07_concurrent_edit_rejected(self):
        p = self.store.preview_edit(term())
        other = lex.ManagedLexiconStore(self.root); other.approve(other.preview_edit(term("other", "Other"))["token"])
        with self.assertRaises(lex.LexiconError): self.store.approve(p["token"])
        self.assertEqual(self.store.load()["document"]["entries"][0]["reading"], "other")
    def test_08_relation_closure_and_json_refusal(self):
        self.add(term("h2o", "H₂O", alias="水", alias_reading="ㄕㄨㄟˇ"))
        value = self.store.load(); entry = next(e for e in value["document"]["entries"] if e["term_type"] != "zh_phrase")
        data = self.store.export(selected_ids=[entry["entry_id"]])
        self.assertEqual(len(lex.decode(data)["document"]["entries"]), 2)
        with self.assertRaises(lex.LexiconError): self.store.export("json")
    def test_09_edit_preserves_relations(self):
        self.add(term("h2o", "H₂O", alias="水", alias_reading="ㄕㄨㄟˇ"))
        old = next(e for e in self.store.load()["document"]["entries"] if e["term_type"] != "zh_phrase")
        p = self.store.preview_edit(term("water", "H₂O"), old_id=old["entry_id"])
        self.store.approve(p["token"])
        value = self.store.load()
        self.assertEqual(value["relations"][0]["target_id"], lex.entry_id("technical_alias", "water", "H₂O"))
    def test_10_delete_explicit_and_native_not_touched(self):
        sentinel = Path(self.temp.name) / "userphrase.dat"; sentinel.write_bytes(b"untouched synthetic native")
        self.add(); identity = self.store.load()["document"]["entries"][0]["entry_id"]
        self.store.approve(self.store.preview_edit(delete_ids=[identity])["token"])
        self.assertEqual(self.store.status()["count"], 0); self.assertEqual(sentinel.read_bytes(), b"untouched synthetic native")
    def test_11_merge_keeps_missing_local_and_conflict(self):
        self.add(); incoming = self.store.load(); incoming["document"]["entries"][0]["annotation"] = "外部"
        p = self.store.preview_import(lex.encode(incoming))
        self.assertEqual(len(p["conflicts"]), 1)
        self.assertEqual(p["value"]["document"]["entries"][0]["annotation"], "合成測試")
        identity = incoming["document"]["entries"][0]["entry_id"]
        p = self.store.preview_import(lex.encode(incoming), choose_incoming=[identity])
        self.store.approve(p["token"])
        self.assertEqual(self.store.load()["document"]["entries"][0]["annotation"], "外部")
        self.add(term("other", "Other"))
        self.store.approve(self.store.preview_import(lex.encode(incoming))["token"])
        self.assertEqual(self.store.status()["count"], 2)
    def test_12_replace_requires_explicit_mode(self):
        self.add(); p = self.store.preview_import(lex.encode(lex.empty()), replace=True)
        self.assertEqual(self.store.status()["count"], 1)
        self.store.approve(p["token"]); self.assertEqual(self.store.status()["count"], 0)
    def test_13_rollback_checks_revision(self):
        old = self.add(); self.add(term("other", "Other"))
        with self.assertRaises(lex.LexiconError): self.store.rollback(old["revision"])
        self.store.rollback(self.store.status()["revision"])
        self.assertEqual(self.store.status()["count"], 1)
    def test_14_toggle_retains_rollback(self):
        self.add(); self.add(term("other", "Other"))
        status = self.store.set_enabled(False, self.store.status()["revision"])
        self.assertFalse(status["enabled"])
        self.store.rollback(status["revision"])
        self.assertEqual(self.store.status()["count"], 1)
    def test_15_source_approval_not_deployment(self):
        value = lex.empty(); value["document"]["document_type"] = "approved"
        p = self.store.preview_import(lex.encode(value))
        self.assertFalse(self.root.exists()); self.assertFalse(self.store.status()["enabled"])
        self.assertIn("token", p)
    def test_16_root_symlink_rejected(self):
        self.root.symlink_to(Path(self.temp.name), target_is_directory=True)
        with self.assertRaises(lex.LexiconError): self.store.status()
    def test_17_active_symlink_rejected(self):
        self.root.mkdir(); (self.root / "active.json").symlink_to(Path(self.temp.name) / "absent")
        with self.assertRaises(lex.LexiconError): self.store.status()
    def test_18_corrupt_state_preserved(self):
        self.add(); (self.root / "active.json").write_bytes(b"corrupt")
        with self.assertRaises(lex.LexiconError): self.store.status()
        self.assertEqual((self.root / "active.json").read_bytes(), b"corrupt")
    def test_19_state_digest_mismatch(self):
        self.add(); state = json.loads((self.root / "active.json").read_text())
        state["checksum"] = "0"*64; (self.root / "active.json").write_bytes(lex.canonical(state))
        with self.assertRaises(lex.LexiconError): self.store.status()
    def test_20_snapshot_corruption_rejected(self):
        self.add(); self.add(term("other", "Other"))
        state = json.loads((self.root / "active.json").read_text())
        (self.root / ("snapshot-"+state["previous"]+".json")).write_bytes(b"corrupt")
        with self.assertRaises(lex.LexiconError): self.store.rollback(state["revision"])
        self.assertEqual(self.store.status()["count"], 2)
    def test_21_sqlite_unknown_schema_rejected(self):
        value = lex.empty()
        for sql in ("CREATE VIEW evil AS SELECT 1", "CREATE TRIGGER evil AFTER INSERT ON entries BEGIN SELECT 1; END"):
            db = sqlite3.connect(":memory:"); db.deserialize(lex.encode(value)); db.execute(sql); db.commit()
            with self.assertRaises(lex.LexiconError): lex.decode(db.serialize())
            db.close()
    def test_22_sqlite_payload_mismatch_rejected(self):
        self.add(); db = sqlite3.connect(":memory:"); db.deserialize(self.store.export()); db.execute("UPDATE entries SET reading='wrong'"); db.commit()
        with self.assertRaises(lex.LexiconError): lex.decode(db.serialize())
        db.close()
    def test_23_control_and_unknown_fields_rejected(self):
        for edit in (term(text="bad\u202e"), term(reading="a"), term(alias="水"), term(alias="水", alias_reading="wrong")):
            with self.assertRaises(lex.LexiconError): self.store.preview_edit(edit)
        value = lex.empty(); value["document"]["unexpected"] = True
        with self.assertRaises(lex.LexiconError): lex.validate(value)
    def test_24_case_collision_preview(self):
        self.add(term("code", "Code")); value = lex.edit_value(lex.empty(), term("CODE", "Code"))
        p = self.store.preview_import(lex.encode(value))
        self.assertEqual(len(p["case_collisions"]), 1)
    def test_26_valid_backup_recovery_never_writes(self):
        self.add(); self.add(term("other", "Other"))
        (self.root / "active.json").write_bytes(b"corrupt")
        self.assertTrue(self.store.status()["recovered"])
        self.assertEqual(self.store.status()["count"], 1)
        self.assertEqual((self.root / "active.json").read_bytes(), b"corrupt")
        (self.root / "backup.json").write_bytes(b"also corrupt")
        with self.assertRaises(lex.LexiconError): self.store.load()
    def test_25_portable_schema_and_readonly_export(self):
        self.add(); before = (self.root / "active.json").read_bytes()
        data = self.store.export(); db = sqlite3.connect(":memory:"); db.deserialize(data)
        self.assertEqual(db.execute("PRAGMA application_id").fetchone()[0], 0x4149424c)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
        self.assertEqual(set(r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")), set(lex.TABLES))
        self.assertEqual((self.root / "active.json").read_bytes(), before); db.close()


    def test_27_stale_gui_edit_preserves_newer_annotation(self):
        self.add()
        loaded_revision = self.store.status()["revision"]
        identity = self.store.load()["document"]["entries"][0]["entry_id"]
        other = lex.ManagedLexiconStore(self.root)
        other.approve(other.preview_edit(term(annotation="另一視窗的新註解"), old_id=identity)["token"])
        before = (self.root / "active.json").read_bytes()
        with self.assertRaises(lex.LexiconError):
            self.store.preview_edit(term(), old_id=identity, expected_revision=loaded_revision)
        self.assertEqual((self.root / "active.json").read_bytes(), before)
        self.assertEqual(self.store.load()["document"]["entries"][0]["annotation"], "另一視窗的新註解")
        fresh = self.store.status()["revision"]
        preview = self.store.preview_edit(term(annotation="重新載入後的修改"), old_id=identity, expected_revision=fresh)
        self.store.approve(preview["token"])
        self.assertEqual(self.store.load()["document"]["entries"][0]["annotation"], "重新載入後的修改")

    def test_28_stale_gui_delete_preserves_newer_entry(self):
        self.add()
        loaded_revision = self.store.status()["revision"]
        identity = self.store.load()["document"]["entries"][0]["entry_id"]
        other = lex.ManagedLexiconStore(self.root)
        other.approve(other.preview_edit(term(annotation="較新內容"), old_id=identity)["token"])
        before = (self.root / "active.json").read_bytes()
        with self.assertRaises(lex.LexiconError):
            self.store.preview_edit(delete_ids=[identity], expected_revision=loaded_revision)
        self.assertEqual((self.root / "active.json").read_bytes(), before)
        self.assertEqual(self.store.status()["count"], 1)

    def test_29_empty_gui_revision_is_checked_not_omitted(self):
        preview = self.store.preview_edit(term(), expected_revision=None)
        self.assertFalse(self.root.exists())
        other = lex.ManagedLexiconStore(self.root)
        other.approve(other.preview_edit(term("other", "Other"))["token"])
        with self.assertRaises(lex.LexiconError):
            self.store.preview_edit(term(), expected_revision=None)
        with self.assertRaises(lex.LexiconError):
            self.store.approve(preview["token"])

    def test_30_gui_revision_check_uses_writer_lock(self):
        self.add()
        revision = self.store.status()["revision"]
        with self.store._lock():
            with self.assertRaises(lex.LexiconError):
                lex.ManagedLexiconStore(self.root).preview_edit(term("other", "Other"), expected_revision=revision)


    def test_31_snapshot_never_pairs_old_form_with_new_revision(self):
        first = self.add()
        identity = self.store.load()["document"]["entries"][0]["entry_id"]
        original_reader = self.store._state
        calls = []
        def concurrent_read():
            calls.append(True)
            state = original_reader()
            other = lex.ManagedLexiconStore(self.root)
            other.approve(other.preview_edit(term(annotation="新視窗"), old_id=identity)["token"])
            return state
        self.store._state = concurrent_read
        value, status = self.store.load_snapshot()
        self.store._state = original_reader
        self.assertEqual(len(calls), 1)
        self.assertEqual(value["document"]["entries"][0]["annotation"], "合成測試")
        self.assertEqual(status["revision"], first["revision"])
        with self.assertRaises(lex.LexiconError):
            self.store.preview_edit(term(), old_id=identity, expected_revision=status["revision"])
        self.assertEqual(self.store.load()["document"]["entries"][0]["annotation"], "新視窗")

if __name__ == "__main__": unittest.main()
