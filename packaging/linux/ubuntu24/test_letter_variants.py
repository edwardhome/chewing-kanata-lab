#!/usr/bin/env python3
"""Letter candidate validation/storage tests with explicitly isolated files."""
import copy
import json
import os
from pathlib import Path
import string
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'resources'))
import letter_variants as variants
import settings_store as store


def document():
    return {'version': 1, 'enabled': True, 'letters': {key: [] for key in string.ascii_lowercase}}


class LetterVariantsTests(unittest.TestCase):
    def setUp(self):
        if not os.environ.get('TMPDIR'):
            raise RuntimeError('TMPDIR must point to an isolated Project test directory')
        self.temp = tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'])
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'config/letter-variants.json'
        self.doc = document()
        self.doc['letters']['a'] = ['a', 'A', 'Å', 'α']

    def write(self, raw):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(raw)

    def test_bundled_defaults_have_all_letters_and_expected_candidates(self):
        defaults = variants.load_defaults()
        self.assertEqual(set(defaults['letters']), set(string.ascii_lowercase))
        self.assertEqual(defaults['letters']['a'][:4], ['a','A','Å','α'])
        self.assertEqual(defaults['letters']['l'][:4], ['l','L','Λ','λ'])
        self.assertLessEqual(len(variants.encode(defaults)), variants.MAX_BYTES)

    def test_roundtrip_preserves_exact_order_case_and_unicode(self):
        self.doc['letters']['m'] = ['μ','µ','M','Μ']
        self.assertEqual(variants.decode(variants.encode(self.doc)), self.doc)

    def test_missing_file_loads_defaults_without_writing(self):
        snapshot = variants.load_snapshot(self.path)
        self.assertIsNone(snapshot.error)
        self.assertEqual(snapshot.source, 'default')
        self.assertIsNone(snapshot.revision)
        self.assertFalse(self.path.exists())

    def test_explicit_empty_and_disabled_override_defaults(self):
        empty = document(); empty['enabled'] = False
        variants.save_document(empty, None, self.path)
        self.assertEqual(variants.load_snapshot(self.path).document, empty)

    def test_original_is_first_and_deduplicated_for_both_cases(self):
        self.assertEqual(variants.preview_candidates(self.doc,'a','A'),['A','a','Å','α'])
        self.assertEqual(variants.preview_candidates(self.doc,'a','a'),['a','A','Å','α'])
        self.doc['letters']['a'] = []
        self.assertEqual(variants.preview_candidates(self.doc,'a','A'),['A'])

    def test_disabled_table_keeps_only_original(self):
        self.doc['enabled'] = False
        self.assertEqual(variants.preview_candidates(self.doc,'a','A'),['A'])

    def test_exact_top_level_fields(self):
        for key, value in [('unknown',1), ('version',None), ('letters',None)]:
            with self.subTest(key=key):
                bad=copy.deepcopy(self.doc); bad[key]=value
                with self.assertRaises(ValueError): variants.encode(bad)
        bad=copy.deepcopy(self.doc); del bad['enabled']
        with self.assertRaises(ValueError): variants.encode(bad)

    def test_version_and_enabled_types_are_exact(self):
        for version in (True, 1.0, '1', 2):
            bad=copy.deepcopy(self.doc); bad['version']=version
            with self.assertRaises(ValueError): variants.encode(bad)
        for enabled in (0,1,'true',None):
            bad=copy.deepcopy(self.doc); bad['enabled']=enabled
            with self.assertRaises(ValueError): variants.encode(bad)

    def test_exact_26_lowercase_keys(self):
        for action in ('missing','uppercase','extra'):
            bad=copy.deepcopy(self.doc)
            if action=='missing': del bad['letters']['z']
            elif action=='uppercase': bad['letters']['A']=bad['letters'].pop('a')
            else: bad['letters']['ab']=[]
            with self.assertRaises(ValueError): variants.encode(bad)

    def test_zero_to_64_candidates_and_no_65th(self):
        self.doc['letters']['z']=[chr(0x400+i) for i in range(64)]
        variants.encode(self.doc)
        self.doc['letters']['z'].append(chr(0x440))
        with self.assertRaises(ValueError): variants.encode(self.doc)

    def test_duplicate_candidates_rejected_but_case_distinct_allowed(self):
        self.doc['letters']['a']=['A','a']; variants.encode(self.doc)
        self.doc['letters']['a'].append('A')
        with self.assertRaises(ValueError): variants.encode(self.doc)

    def test_candidate_length_scalar_and_utf8_limits(self):
        for valid in ('a','abcdefgh',chr(0x1d400)*8,'a'+chr(0x301)):
            self.assertEqual(variants.validate_candidate(valid),valid)
        for invalid in ('','abcdefghi',chr(0x1d400)*9,True,17,[]):
            with self.assertRaises(ValueError): variants.validate_candidate(invalid)

    def test_all_unicode_whitespace_rejected(self):
        for code in (9,10,13,32,0x85,0xa0,0x1680,0x2000,0x2007,0x2028,0x2029,0x202f,0x205f,0x3000):
            with self.subTest(code=code), self.assertRaises(ValueError):
                variants.validate_candidate('a'+chr(code))

    def test_control_surrogate_bidi_and_zero_width_rejected(self):
        values=[0,31,127,0x9f,0xd800,0xdfff,0xad,0x61c,0xfeff]
        values += list(range(0x200b,0x2010))+list(range(0x202a,0x202f))+list(range(0x2060,0x2070))
        for code in values:
            with self.subTest(code=code), self.assertRaises(ValueError):
                variants.validate_candidate(chr(code))

    def test_wrong_candidate_array_and_item_types(self):
        for values in ('a',{},None,[None],['a',3]):
            bad=copy.deepcopy(self.doc); bad['letters']['a']=values
            with self.assertRaises(ValueError): variants.encode(bad)

    def test_duplicate_json_keys_rejected(self):
        raw=variants.encode(self.doc).replace(b'"version": 1',b'"version": 1, "version": 1')
        with self.assertRaises(ValueError): variants.decode(raw)
        raw=variants.encode(self.doc).replace(b'"z": []',b'"z": [], "z": []')
        with self.assertRaises(ValueError): variants.decode(raw)

    def test_invalid_utf8_nonfinite_and_malformed_json(self):
        for raw in (b'\xff',b'{',b'NaN',b'Infinity',b'[]',b'null'):
            with self.assertRaises(ValueError): variants.decode(raw)

    def test_oversized_input_and_encoded_output_rejected(self):
        with self.assertRaises(ValueError): variants.decode(b' '*(variants.MAX_BYTES+1))
        huge=document()
        for key in huge['letters']:
            huge['letters'][key]=[chr(0x10000+i)*8 for i in range(64)]
        with self.assertRaises(ValueError): variants.encode(huge)

    def test_malformed_file_returns_error_without_overwrite(self):
        raw=b'{broken'
        self.write(raw)
        snapshot=variants.load_snapshot(self.path)
        self.assertIsNone(snapshot.document)
        self.assertIsNotNone(snapshot.error)
        self.assertTrue(snapshot.can_replace)
        self.assertEqual(snapshot.revision,store.revision(raw))
        self.assertEqual(self.path.read_bytes(),raw)

    def test_symlink_and_directory_are_not_replaced(self):
        target=self.root/'target'; target.write_bytes(b'original')
        self.path.parent.mkdir()
        self.path.symlink_to(target)
        snapshot=variants.load_snapshot(self.path)
        self.assertFalse(snapshot.can_replace)
        with self.assertRaises(ValueError): variants.save_document(self.doc,None,self.path)
        self.assertEqual(target.read_bytes(),b'original')
        self.path.unlink(); self.path.mkdir()
        self.assertFalse(variants.load_snapshot(self.path).can_replace)

    def test_explicit_repair_keeps_invalid_original_backup(self):
        raw=b'{broken\n'
        self.write(raw)
        snapshot=variants.load_snapshot(self.path)
        revision,backup=variants.save_document(self.doc,snapshot.revision,self.path)
        self.assertEqual(Path(backup).read_bytes(),raw)
        self.assertEqual(variants.load_snapshot(self.path).document,self.doc)
        self.assertEqual(revision,store.revision(self.path.read_bytes()))

    def test_save_preserves_exact_prior_bytes(self):
        raw=json.dumps(self.doc,ensure_ascii=False,separators=(',',':')).encode()
        self.write(raw)
        changed=copy.deepcopy(self.doc); changed['letters']['a'].reverse()
        revision,backup=variants.save_document(changed,store.revision(raw),self.path)
        self.assertEqual(Path(backup).read_bytes(),raw)
        self.assertEqual(variants.decode(self.path.read_bytes()),changed)

    def test_concurrent_edit_is_preserved(self):
        revision,_=variants.save_document(self.doc,None,self.path)
        external=copy.deepcopy(self.doc); external['enabled']=False
        self.write(variants.encode(external))
        with self.assertRaisesRegex(ValueError,'其他視窗'):
            variants.save_document(self.doc,revision,self.path)
        self.assertEqual(variants.decode(self.path.read_bytes()),external)

    def test_invalid_write_creates_no_file_or_backup(self):
        self.doc['letters']['a']=['a','a']
        with self.assertRaises(ValueError): variants.save_document(self.doc,None,self.path)
        self.assertFalse(self.path.exists())

    def test_replace_does_not_mutate_source_and_preserves_other_letters(self):
        previous=copy.deepcopy(self.doc)
        result=variants.replace_candidates(self.doc,'a',['α','Å'])
        self.assertEqual(self.doc,previous)
        self.assertEqual(result['letters']['a'],['α','Å'])
        self.assertEqual(result['letters']['z'],previous['letters']['z'])

    def test_unicode_descriptions_distinguish_lookalikes(self):
        for value, fragment in [('A','U+0041 LATIN'),('Α','U+0391 GREEK'),('μ','U+03BC GREEK'),('µ','U+00B5 MICRO')]:
            self.assertIn(fragment,variants.candidate_description(value))


if __name__ == '__main__':
    unittest.main(verbosity=2)
