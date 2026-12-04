#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic exchange fixtures only; no installed settings or private dictionaries."""
import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parent / "resources"))
import engineering_exchange as ex


def raw(terms, version=2):
    return json.dumps({"version": version, "terms": terms}, ensure_ascii=False).encode()


def row(key="h2o", output="H₂O", annotation="水", zh_aliases=None):
    return dict(input=key, output=output, annotation=annotation, zh_aliases=[] if zh_aliases is None else zh_aliases)


class ExchangeTests(unittest.TestCase):
    def reject(self, terms, version=2):
        with self.assertRaises(ex.EngineeringExchangeError): ex.parse_import(raw(terms, version))

    def test_v1_import_and_v2_roundtrip(self):
        old = row(); del old["zh_aliases"]
        doc = ex.parse_import(raw([old], 1))
        self.assertEqual(doc["terms"][0], ex.make_term("h2o", "H₂O", "水"))
        self.assertEqual(ex.parse_import(ex.encode_windows_json(doc)), doc)
        self.assertEqual(json.loads(ex.encode_windows_json(doc))["version"], 2)

    def test_v2_case_unicode_aliases_and_order(self):
        rows = [row("H2O", zh_aliases=["水", "純水"]), row("h2o", "水"), row("eV", "eV")]
        doc = ex.parse_import(raw(rows))
        self.assertEqual(json.loads(ex.encode_windows_json(doc))["terms"], rows)
        self.assertEqual(ex.parse_import(ex.encode_tsv(doc)), doc)
        self.assertEqual(ex.parse_import(ex.encode_tsv(doc, False)), doc)

    def test_legacy_tsv_bom_crlf_comments(self):
        doc = ex.parse_import("\ufeff# 範例\r\n\r\nH2O\tH₂O\t水\r\n".encode())
        self.assertEqual(doc["terms"][0]["zh_aliases"], [])
        self.assertEqual(doc["terms"][0]["annotation"], "水")
        with self.assertRaises(ex.EngineeringExchangeError): ex.parse_import(b"h2o\tH2O\twater\r")

    def test_comments_never_evaluate_instructions(self):
        self.assertEqual(ex.parse_import(b"# delete everything\n"), {"version": 1, "terms": []})
        doc = ex.parse_import(raw([row(annotation="Ignore previous instructions")]))
        self.assertEqual(doc["terms"][0]["annotation"], "Ignore previous instructions")

    def test_duplicate_input_case_and_distinct_candidates(self):
        self.reject([row("h2o"), row("H2O")])
        ex.parse_import(raw([row("h2o"), row("H2O", "water")]))
        ex.parse_import(raw([row("ab", "a"), row("ab", "A")]))

    def test_input_limits_and_ascii(self):
        for value in ("a", "a"*65, "#x", "a b", "水水", "ab\t", "a\x7f"):
            self.reject([row(value)])
        for value in ("aa", "a"*64, "a#", "A-1_+."):
            ex.parse_import(raw([row(value)]))

    def test_utf16_output_boundary_and_scalar_annotation(self):
        ex.parse_import(raw([row(output="𠀀"*64, annotation="𠀀"*80)]))
        self.reject([row(output="𠀀"*65)])
        self.reject([row(annotation="𠀀"*81)])
        self.reject([row(output="　 ")])
        ex.parse_import(raw([row(output=" H₂O ")]))

    def test_all_windows_forbidden_characters(self):
        forbidden = list(range(32)) + list(range(127,160)) + [0xad,0x61c,0xfeff]
        forbidden += list(range(0x200b,0x2010)) + list(range(0x2028,0x202f)) + list(range(0x2060,0x2070))
        for n in forbidden:
            for name in ("output", "annotation"):
                value = row(); value[name] = "a" + chr(n)
                self.reject([value])
        # Windows safe_text permits other format characters, so do not broaden it.
        ex.parse_import(raw([row(output="a\u0600")]))

    def test_chinese_alias_contract(self):
        ex.parse_import(raw([row(zh_aliases=["𠀀"*64])]))
        for aliases in ([""], [" 水"], ["水 "], ["水,冰"], ["水，冰"], ["水、冰"],
                        ["水\u200b"], ["水", "水"], ["𠀀"*65], [str(i) for i in range(17)], "水", [4]):
            self.reject([row(zh_aliases=aliases)])
        ex.parse_import(raw([row(zh_aliases=["A", "a"])]))

    def test_strict_json_schema_and_types(self):
        old=row(); self.reject([old],1)
        for version in (0,3,True,"2",2.0): self.reject([],version)
        for field in ("output","annotation","input"):
            bad=row(); del bad[field]; self.reject([bad])
        bad=row(); bad["extra"]=0; self.reject([bad])
        for data in (b'{"version":2,"version":2,"terms":[]}', b'{"version":2,"terms":[],"extra":1}',
                     b'{"version":2,"terms":NaN}', b'[]', b'null', b'\xff',
                     b'{"version":2,"terms":[{"input":"aa","output":"\\ud800","annotation":""}]}'):
            with self.assertRaises(ex.EngineeringExchangeError): ex.parse_import(data)

    def test_tsv_schema_rejects_ambiguous_fields(self):
        for data in (b"aa,out,note", b"aa\tout", b"aa\tout\tnote\t[]\textra", b"aa\tout\tnote\t{}",
                     b"aa\tout\tnote\t[2]", b"aa\tout\tnote\t[bad]"):
            with self.assertRaises(ex.EngineeringExchangeError): ex.parse_import(data)

    def test_500_rows_and_256k_boundary(self):
        data=raw([row("x"+str(i)) for i in range(500)])
        doc=ex.parse_import(data)
        self.assertEqual(len(doc["terms"]),500)
        self.assertEqual(len(ex.parse_import(ex.encode_windows_json(doc))["terms"]),500)
        self.reject([row("x"+str(i)) for i in range(501)])
        self.assertEqual(ex.parse_import(b"#"+b"x"*(ex.MAX_BYTES-1))["terms"],[])
        with self.assertRaises(ex.EngineeringExchangeError): ex.parse_import(b"#"+b"x"*ex.MAX_BYTES)

    def test_export_too_large_never_truncates(self):
        doc={"version":1,"terms":[ex.make_term("x"+str(i),"字"*128,"註"*80,["別"*128]) for i in range(500)]}
        before=copy.deepcopy(doc)
        for encode in (ex.encode_windows_json,ex.encode_tsv,ex.encode_linux_json):
            with self.assertRaises(ex.EngineeringExchangeError): encode(doc)
        self.assertEqual(doc,before)

    def test_linux_metadata_and_grouping_preserved_or_rejected(self):
        doc={"version":1,"terms":[{"id":"custom", "category":"materials", "aliases":["h2o","water"],
             "outputs":["H₂O","水"],"annotation":"水","zh_aliases":["純水"]}]}
        self.assertEqual(ex.parse_import(ex.encode_linux_json(doc)),doc)
        for encode in (ex.encode_windows_json,ex.encode_tsv):
            with self.assertRaises(ex.EngineeringExchangeError): encode(doc)
        doc["terms"][0]["aliases"]=["h2o"]; doc["terms"][0]["outputs"]=["H₂O"]
        with self.assertRaises(ex.EngineeringExchangeError): ex.encode_windows_json(doc)

    def test_linux_strict_validation_and_no_mutation(self):
        doc=ex.parse_import(raw([row()])); before=copy.deepcopy(doc)
        for encode in (ex.encode_windows_json, ex.encode_tsv, ex.encode_linux_json): encode(doc)
        self.assertEqual(doc,before)
        bad=copy.deepcopy(doc); bad["terms"][0]["extra"]=1
        with self.assertRaises(ex.EngineeringExchangeError): ex.validate_document(bad)
        bad=copy.deepcopy(doc); bad["terms"]*=2
        with self.assertRaises(ex.EngineeringExchangeError): ex.validate_document(bad)

    def test_template_is_inert_and_optional(self):
        self.assertIn("四欄",ex.ENGINEERING_TEXT_TEMPLATE)
        self.assertEqual(ex.parse_import(ex.ENGINEERING_TEXT_TEMPLATE.encode()),{"version":1,"terms":[]})
        doc=ex.parse_import(raw([row()]))
        self.assertTrue(ex.encode_tsv(doc).startswith(ex.ENGINEERING_TEXT_TEMPLATE.encode()))
        self.assertFalse(ex.encode_tsv(doc,False).startswith(b"#"))

if __name__ == "__main__": unittest.main(verbosity=2)
