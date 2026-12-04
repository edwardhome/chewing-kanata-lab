#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Write public synthetic runtime fixtures only to a new requested directory."""
from pathlib import Path
import sys
import copy
repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(repo / "packaging/linux/ubuntu24"))
import ai_chewing_lexicon as lex
root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=False)
store = lex.ManagedLexiconStore(root / "approved")
for term in [dict(term_type="technical_alias", reading="testkey", text="TestOutput", annotation="合成", alias="", alias_reading=""), dict(term_type="zh_phrase", reading="ㄘㄜˋ-ㄕˋ", text="測試", annotation="", alias="", alias_reading="")]:
    store.approve(store.preview_edit(term)["token"])
state = lex.parse_json((root / "approved/active.json").read_bytes(), lex.MAX_SQLITE)
for label in ("corrupt", "foreign", "mismatch", "bad-id", "disabled", "backup"):
    directory = root / label
    directory.mkdir()
    value = copy.deepcopy(state)
    if label == "foreign": value["locally_approved"] = False
    if label == "mismatch": value["checksum"] = "0" * 64
    if label == "bad-id":
        value["value"]["document"]["entries"][0]["entry_id"] = "0" * 64
        value["checksum"] = lex.digest(value["value"])
    if label == "disabled": value["enabled"] = False
    (directory / "active.json").write_bytes(b"corrupt" if label in ("corrupt", "backup") else lex.canonical(value))
    if label == "backup": (directory / "backup.json").write_bytes(lex.canonical(state))
(root / "linked").symlink_to(root / "approved", target_is_directory=True)
