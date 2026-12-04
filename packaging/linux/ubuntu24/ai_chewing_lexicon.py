#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline managed lexicon. Never discovers or opens native Chewing dictionaries.

Exchange validation follows Windows policy-core shared_lexicon/unified_sqlite.
Preview objects stay in this process until explicit approval; source approval is
never local approval. Paths and entry contents are not included in errors.
"""
from __future__ import annotations
import copy
from contextlib import nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import tempfile
import unicodedata

MAX_JSON = 8 * 1024 * 1024
MAX_SQLITE = 16 * 1024 * 1024
KINDS = {"zh_phrase", "english_term", "technical_alias", "unicode_mapping"}
TABLES = {
    "metadata": "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "entries": "CREATE TABLE entries (entry_id TEXT PRIMARY KEY, position INTEGER NOT NULL UNIQUE, term_type TEXT NOT NULL, reading TEXT NOT NULL, text TEXT NOT NULL, payload TEXT NOT NULL)",
    "relations": "CREATE TABLE relations (source_id TEXT NOT NULL, target_id TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY (source_id, target_id, kind))",
}

class LexiconError(ValueError):
    pass

def require(condition, message="詞庫格式或內容不合法。"):
    if not condition:
        raise LexiconError(message)

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def _pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "JSON 有重複欄位。")
        result[key] = value
    return result

def parse_json(data, limit=MAX_JSON):
    require(isinstance(data, bytes) and len(data) <= limit)
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(LexiconError("無效數值。")))
        def depth(item, level=0):
            require(level <= 12, "JSON 層數超過限制。")
            if isinstance(item, dict):
                for child in item.values(): depth(child, level + 1)
            elif isinstance(item, list):
                for child in item: depth(child, level + 1)
        depth(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise LexiconError("JSON 內容無法讀取。") from exc

def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys() and value.keys() <= set(required) | set(optional))

def safe(value, limit):
    if not isinstance(value, str) or not value: return False
    try:
        return len(value.encode("utf-16-le")) // 2 <= limit and all(unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp", "Cs"} for c in value)
    except UnicodeError:
        return False

def entry_id(kind, reading, text):
    result = hashlib.sha256()
    for value in (kind, reading, text):
        raw = value.encode("utf-8")
        result.update(len(raw).to_bytes(8, "big")); result.update(raw)
    return result.hexdigest()

def validate_entry(entry):
    fields(entry, {"entry_id", "term_type", "reading", "text", "source", "review"},
           {"usage", "model_suggestion", "category", "annotation", "sources", "policy"})
    kind, reading, text = entry["term_type"], entry["reading"], entry["text"]
    require(isinstance(kind, str) and kind in KINDS and isinstance(reading, str) and safe(text, 128) and safe(entry["source"], 80))
    require(entry["entry_id"] == entry_id(kind, reading, text))
    for key in ("annotation", "category"):
        require(entry.get(key) is None or safe(entry[key], 80))
    sources = entry.get("sources")
    require(sources is None or isinstance(sources, list) and len(sources) <= 16 and all(safe(s, 512) for s in sources))
    require(entry.get("policy") in (None, "candidate_only"))
    review = entry["review"]
    fields(review, {"status", "user_confirmed"})
    require(isinstance(review["status"], str) and review["status"] in {"observed", "proposed", "approved", "rejected"} and type(review["user_confirmed"]) is bool)
    usage = entry.get("usage")
    if usage is not None:
        fields(usage, {"commit_count", "manual_selection_count"})
        require(all(type(v) is int for v in usage.values()) and 0 <= usage["manual_selection_count"] <= usage["commit_count"] <= 2**63-1)
    if kind == "zh_phrase":
        syllables = reading.split("-")
        require(1 <= len(syllables) <= 8 and len(syllables) == len(text))
        require(all(0x3400 <= ord(c) <= 0x9fff or 0x20000 <= ord(c) <= 0x323af for c in text))
        require(all(re.fullmatch(r"[ㄅ-ㄙ]?[ㄧ-ㄩ]?[ㄚ-ㄦ]?[ˊˇˋ˙]?", s) and any('ㄅ' <= c <= 'ㄩ' for c in s) for s in syllables))
    else:
        require(2 <= len(reading) <= 64 and all(33 <= ord(c) <= 126 for c in reading))
    suggestion = entry.get("model_suggestion")
    if suggestion is not None:
        fields(suggestion, {"suggestion_id", "origin_entry_id", "reason", "model_id"}, {"model_version", "suggested_annotation", "suggested_category"})
        require(safe(suggestion["suggestion_id"], 80) and isinstance(suggestion["origin_entry_id"], str) and re.fullmatch(r"[0-9a-f]{64}", suggestion["origin_entry_id"]))
        for key, limit in (("reason", 512), ("model_id", 128)):
            require(safe(suggestion[key], limit))
        for key, limit in (("model_version", 128), ("suggested_annotation", 80), ("suggested_category", 80)):
            require(suggestion.get(key) is None or safe(suggestion[key], limit))

def validate(value):
    fields(value, {"document", "relations"})
    doc, relations = value["document"], value["relations"]
    fields(doc, {"format", "schema_version", "document_type", "dictionary_version", "entries"})
    require(doc["format"] == "ai-bopomofo.lexicon" and doc["schema_version"] == "1.0.0" and isinstance(doc["document_type"], str) and doc["document_type"] in {"review", "approved"})
    require(safe(doc["dictionary_version"], 80) and isinstance(doc["entries"], list) and len(doc["entries"]) <= 20000)
    ids = {}
    for entry in doc["entries"]:
        validate_entry(entry)
        require(entry["entry_id"] not in ids, "重複詞條識別碼。")
        ids[entry["entry_id"]] = entry["term_type"]
    require(isinstance(relations, list) and len(relations) <= 40000)
    seen = set()
    for relation in relations:
        fields(relation, {"source_id", "target_id", "kind"})
        key = (relation["source_id"], relation["target_id"], relation["kind"])
        require(key not in seen and relation["kind"] == "equivalent" and ids.get(relation["source_id"]) == "zh_phrase" and ids.get(relation["target_id"]) in KINDS - {"zh_phrase"})
        seen.add(key)
    require(len(canonical(doc)) <= MAX_JSON)
    return value

def empty():
    return {"document": {"format": "ai-bopomofo.lexicon", "schema_version": "1.0.0", "document_type": "review", "dictionary_version": "empty-local", "entries": []}, "relations": []}

def decode(data):
    require(isinstance(data, bytes) and len(data) <= MAX_SQLITE)
    if not data.startswith(b"SQLite format 3\0"):
        return validate({"document": parse_json(data), "relations": []})
    # SQLite is deserialized into private memory; no external WAL, views, triggers,
    # extensions, migrations or filesystem-backed database is consulted.
    try:
        with sqlite3.connect(":memory:") as db:
            db.deserialize(data)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1048576)
            db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 8192)
            db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 32)
            require(db.execute("PRAGMA application_id").fetchone()[0] == 0x4149424c)
            require(db.execute("PRAGMA user_version").fetchone()[0] == 1)
            objects = db.execute("SELECT type,name,sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name LIMIT 4").fetchall()
            require(len(objects) == 3)
            norm = lambda sql: ''.join(sql.lower().split())
            for kind, name, sql in objects:
                require(kind == "table" and name in TABLES and norm(sql) == norm(TABLES[name]))
            require(db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok")
            meta = dict(db.execute("SELECT key,value FROM metadata LIMIT 5"))
            fields(meta, {"dictionary_version", "document_type", "format", "schema_version"})
            require(meta["format"] == "ai-bopomofo.sqlite" and meta["schema_version"] == "1.0.0")
            doc = dict(meta, format="ai-bopomofo.lexicon", entries=[])
            size = 0
            for identity, pos, kind, reading, text, payload in db.execute("SELECT entry_id,position,term_type,reading,text,payload FROM entries ORDER BY position LIMIT 20001"):
                require(pos == len(doc["entries"]) and type(pos) is int and isinstance(payload, str))
                size += len(payload.encode("utf-8")); require(size <= MAX_JSON)
                entry = parse_json(payload.encode("utf-8")); validate_entry(entry)
                require([identity, kind, reading, text] == [entry[k] for k in ("entry_id", "term_type", "reading", "text")])
                doc["entries"].append(entry)
            relations = [dict(zip(("source_id", "target_id", "kind"), row)) for row in db.execute("SELECT source_id,target_id,kind FROM relations ORDER BY source_id,target_id,kind LIMIT 40001")]
            return validate({"document": doc, "relations": relations})
    except (sqlite3.Error, UnicodeError, TypeError, KeyError) as exc:
        raise LexiconError("SQLite 詞庫無法驗證。") from exc

def selected(value, ids=None):
    validate(value)
    if ids is None: return copy.deepcopy(value)
    ids = list(ids); keep = set(ids)
    known = {e["entry_id"] for e in value["document"]["entries"]}
    require(len(keep) == len(ids) and keep <= known, "選取包含不存在或重複的詞條。")
    while True:
        before = len(keep)
        for r in value["relations"]:
            if r["source_id"] in keep or r["target_id"] in keep:
                keep.update((r["source_id"], r["target_id"]))
        if len(keep) == before: break
    result = copy.deepcopy(value)
    result["document"]["entries"] = [e for e in result["document"]["entries"] if e["entry_id"] in keep]
    result["relations"] = [r for r in result["relations"] if r["source_id"] in keep and r["target_id"] in keep]
    return result

def encode(value, format="sqlite"):
    validate(value)
    if format == "json":
        require(not value["relations"], "含中文關聯的詞庫請匯出 SQLite，避免遺失關係。")
        return canonical(value["document"])
    require(format == "sqlite")
    try:
        with sqlite3.connect(":memory:") as db:
            db.execute("PRAGMA application_id=1095320140"); db.execute("PRAGMA user_version=1")
            for sql in TABLES.values(): db.execute(sql)
            doc = value["document"]
            for key in ("format", "schema_version", "document_type", "dictionary_version"):
                db.execute("INSERT INTO metadata VALUES (?,?)", (key, "ai-bopomofo.sqlite" if key == "format" else doc[key]))
            for i, e in enumerate(doc["entries"]):
                db.execute("INSERT INTO entries VALUES (?,?,?,?,?,?)", (e["entry_id"], i, e["term_type"], e["reading"], e["text"], canonical(e).decode()))
            for r in value["relations"]:
                db.execute("INSERT INTO relations VALUES (?,?,?)", (r["source_id"], r["target_id"], r["kind"]))
            db.commit(); data = db.serialize(); require(len(data) <= MAX_SQLITE)
            return data
    except sqlite3.Error as exc:
        raise LexiconError("SQLite 匯出失敗。") from exc

def _entry(kind, reading, text, annotation=""):
    require(isinstance(kind, str) and isinstance(reading, str) and isinstance(text, str))
    result = {"entry_id": entry_id(kind, reading, text), "term_type": kind, "reading": reading, "text": text, "source": "manual-management", "review": {"status": "proposed", "user_confirmed": False}, "policy": "candidate_only"}
    if annotation: result["annotation"] = annotation
    validate_entry(result); return result

def edit_value(base, edit=None, old_id=None, delete_ids=()):
    validate(base)
    removed = set(delete_ids); require(len(removed) == len(delete_ids))
    if old_id is not None: removed.add(old_id)
    known = {e["entry_id"]: e for e in base["document"]["entries"]}
    require(removed <= known.keys(), "詞條已變更，請重新預覽。")
    result = copy.deepcopy(base)
    result["document"]["entries"] = [e for e in result["document"]["entries"] if e["entry_id"] not in removed]
    result["relations"] = [r for r in result["relations"] if r["source_id"] not in removed and r["target_id"] not in removed]
    if edit is not None:
        fields(edit, {"term_type", "reading", "text", "annotation", "alias", "alias_reading"})
        require(bool(edit["alias"]) == bool(edit["alias_reading"]), "中文名稱須填寫已確認讀音。")
        entry = _entry(edit["term_type"], edit["reading"], edit["text"], edit["annotation"])
        require(all(e["entry_id"] != entry["entry_id"] for e in result["document"]["entries"]), "詞條已存在。")
        if old_id is not None:
            links = [r for r in base["relations"] if old_id in (r["source_id"], r["target_id"])]
            require(not links or known[old_id]["term_type"] == entry["term_type"], "有中文關聯的詞條不能直接變更類型。")
            for r in links:
                if r["source_id"] in delete_ids or r["target_id"] in delete_ids: continue
                updated = dict(r)
                for k in ("source_id", "target_id"):
                    if updated[k] == old_id: updated[k] = entry["entry_id"]
                result["relations"].append(updated)
        if edit["alias"]:
            require(entry["term_type"] != "zh_phrase")
            alias = _entry("zh_phrase", edit["alias_reading"], edit["alias"])
            if all(e["entry_id"] != alias["entry_id"] for e in result["document"]["entries"]): result["document"]["entries"].append(alias)
            result["relations"].append({"source_id": alias["entry_id"], "target_id": entry["entry_id"], "kind": "equivalent"})
        if old_id is None: result["document"]["entries"].append(entry)
        else:
            position = next(i for i, e in enumerate(base["document"]["entries"]) if e["entry_id"] == old_id)
            result["document"]["entries"].insert(min(position, len(result["document"]["entries"])), entry)
    relations = {tuple(r[k] for k in ("source_id", "target_id", "kind")): r for r in result["relations"]}
    result["relations"] = [relations[k] for k in sorted(relations)]
    return validate(result)

def merge(base, incoming, choose_incoming=()):
    validate(base); validate(incoming)
    result = copy.deepcopy(base); entries = result["document"]["entries"]
    lookup = {e["entry_id"]: i for i, e in enumerate(entries)}
    conflicts = []; choices = set(choose_incoming)
    require(len(choices) == len(choose_incoming))
    for e in incoming["document"]["entries"]:
        if e["entry_id"] not in lookup:
            lookup[e["entry_id"]] = len(entries); entries.append(copy.deepcopy(e))
        elif entries[lookup[e["entry_id"]]] != e:
            conflicts.append({"existing": copy.deepcopy(entries[lookup[e["entry_id"]]]), "incoming": copy.deepcopy(e)})
            if e["entry_id"] in choices: entries[lookup[e["entry_id"]]] = copy.deepcopy(e)
    require(choices <= {c["incoming"]["entry_id"] for c in conflicts}, "衝突選取已失效。")
    relations = {tuple(r[k] for k in ("source_id", "target_id", "kind")): r for r in base["relations"] + incoming["relations"]}
    result["relations"] = [copy.deepcopy(relations[k]) for k in sorted(relations)]
    collisions = []; readings = {}
    for e in entries:
        if e["term_type"] == "zh_phrase": continue
        key = e["reading"].lower()
        if key in readings and readings[key]["reading"] != e["reading"]:
            collisions.append([readings[key]["entry_id"], e["entry_id"]])
        else: readings[key] = e
    return validate(result), conflicts, collisions

class ManagedLexiconStore:
    """All mutations require explicit caller action; constructor/preview are read-only."""
    def __init__(self, root):
        self.root = Path(root).absolute()
        self._pending = {}
        self._recovered = False

    def _safe_root(self, create=False):
        for p in [self.root, *self.root.parents]:
            require(not p.is_symlink(), "詞庫路徑不可經過符號連結。")
        if create: self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.exists(): require(self.root.is_dir())

    def _read_file(self, name, limit=MAX_SQLITE):
        self._safe_root()
        path = self.root / name
        require(not path.is_symlink(), "詞庫檔案不可為符號連結。")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as f:
            require(stat.S_ISREG(os.fstat(f.fileno()).st_mode))
            data = f.read(limit + 1); require(len(data) <= limit)
            return data

    def _read_state(self, name):
        raw = self._read_file(name)
        if raw is None: return None
        state = parse_json(raw, MAX_SQLITE)
        fields(state, {"format", "revision", "enabled", "locally_approved", "checksum", "previous", "value"})
        require(state["format"] == "ai-chewing.managed.v1" and state["locally_approved"] is True and type(state["enabled"]) is bool)
        require(isinstance(state["revision"], str) and re.fullmatch(r"[a-f0-9]{32}", state["revision"]))
        require(state["previous"] is None or isinstance(state["previous"], str) and re.fullmatch(r"[a-f0-9]{64}", state["previous"]))
        validate(state["value"]); require(digest(state["value"]) == state["checksum"], "詞庫校驗失敗，保留原檔。")
        return state

    def _state(self):
        self._recovered = False
        try:
            state = self._read_state("active.json")
            if state is not None: return state
        except LexiconError:
            # A backup is usable only after full schema and checksum validation.
            backup = self._read_state("backup.json")
            if backup is None: raise
            self._recovered = True
            return backup
        backup = self._read_state("backup.json")
        self._recovered = backup is not None
        return backup

    def status(self):
        state = self._state()
        return {"revision": state["revision"] if state else None, "enabled": state["enabled"] if state else False,
                "count": len(state["value"]["document"]["entries"]) if state else 0,
                "has_previous": bool(state and state["previous"]), "recovered": self._recovered}

    def load(self):
        state = self._state()
        return copy.deepcopy(state["value"]) if state else empty()

    def load_snapshot(self):
        """Return form data and its revision from one immutable state read."""
        state = self._state()
        value = copy.deepcopy(state["value"]) if state else empty()
        status = {"revision": state["revision"] if state else None, "enabled": state["enabled"] if state else False,
                  "count": len(value["document"]["entries"]), "has_previous": bool(state and state["previous"]),
                  "recovered": self._recovered}
        return value, status

    def _preview(self, state, value, conflicts=(), collisions=()):
        validate(value)
        token = secrets.token_hex(24)
        base = state["revision"] if state else None
        self._pending[token] = (base, copy.deepcopy(value))
        return {"token": token, "base_revision": base, "value": copy.deepcopy(value),
                "conflicts": copy.deepcopy(list(conflicts)), "case_collisions": copy.deepcopy(list(collisions))}

    def preview_edit(self, edit=None, old_id=None, delete_ids=(), expected_revision=...):
        # GUI edits originate from a loaded snapshot, before a preview token exists.
        # Validate that revision while holding the same lock as approved writes.
        # A never-created store stays read-only during preview; its empty base is
        # still checked by approve if another process creates it concurrently.
        with self._lock() if self.root.exists() else nullcontext():
            state = self._state()
            if expected_revision is not ...:
                require((state["revision"] if state else None) == expected_revision,
                        "詞庫已由其他操作變更，請重新載入後再編輯。")
            value = edit_value(state["value"] if state else empty(), edit, old_id, delete_ids)
            return self._preview(state, value)

    def preview_import(self, data, selected_ids=None, choose_incoming=(), replace=False):
        incoming = selected(decode(data), selected_ids)
        state = self._state()
        if replace:
            require(not choose_incoming, "全量覆蓋不使用逐項衝突選取。")
            return self._preview(state, incoming)
        value, conflicts, collisions = merge(state["value"] if state else empty(), incoming, choose_incoming)
        return self._preview(state, value, conflicts, collisions)

    def discard(self, token):
        self._pending.pop(token, None)

    def _lock(self):
        self._safe_root(create=True)
        path = self.root / "management.lock"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode))
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except Exception:
            os.close(fd); raise LexiconError("另一個詞庫管理操作正在進行。")
        return os.fdopen(fd, "wb")

    def _atomic(self, name, data):
        require(len(data) <= MAX_SQLITE)
        target = self.root / name
        require(not target.is_symlink())
        fd, temp = tempfile.mkstemp(prefix=".pending-", dir=self.root)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.replace(temp, target)
            dfd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
        finally:
            if os.path.exists(temp): os.unlink(temp)

    def _write(self, old, value, enabled):
        validate(value)
        checksum = digest(value)
        if old:
            old_data = canonical(old["value"])
            snapshot = "snapshot-" + old["checksum"] + ".json"
            existing = self._read_file(snapshot)
            require(existing is None or existing == old_data, "詞庫快照校驗失敗。")
            if existing is None:
                require(sum(1 for _ in self.root.glob("snapshot-*.json")) < 1024, "本機快照數量已達上限。")
                self._atomic(snapshot, old_data)
        state = {"format": "ai-chewing.managed.v1", "revision": secrets.token_hex(16), "enabled": enabled,
                 "locally_approved": True, "checksum": checksum, "previous": old["checksum"] if old else None, "value": value}
        if old: self._atomic("backup.json", canonical(old))
        self._atomic("active.json", canonical(state))
        return {"revision": state["revision"], "enabled": enabled, "count": len(value["document"]["entries"]), "has_previous": old is not None}

    def approve(self, token):
        require(token in self._pending, "預覽已失效，請重新預覽。")
        base, value = self._pending.pop(token)
        with self._lock():
            old = self._state()
            require((old["revision"] if old else None) == base, "詞庫已由其他操作變更，請重新預覽。")
            # External review fields are content only. This local operation is the
            # sole approval authority; the original exchange metadata is retained.
            return self._write(old, value, old["enabled"] if old else True)

    def rollback(self, expected_revision):
        with self._lock():
            old = self._state()
            require(old is not None and old["revision"] == expected_revision, "詞庫已變更，請重新預覽。")
            require(old["previous"] is not None, "沒有可回復的上一版。")
            raw = self._read_file("snapshot-" + old["previous"] + ".json")
            require(raw is not None)
            value = parse_json(raw, MAX_SQLITE); validate(value)
            require(digest(value) == old["previous"])
            return self._write(old, value, old["enabled"])

    def set_enabled(self, enabled, expected_revision):
        require(type(enabled) is bool)
        with self._lock():
            old = self._state()
            require(old is not None and old["revision"] == expected_revision, "詞庫已變更，請重新預覽。")
            # Toggling must not consume the previous content snapshot.
            state = dict(old, enabled=enabled, revision=secrets.token_hex(16))
            self._atomic("backup.json", canonical(old))
            self._atomic("active.json", canonical(state))
            return self.status()

    def export(self, format="sqlite", selected_ids=None):
        value = selected(self.load(), selected_ids)
        value["document"]["dictionary_version"] = "snapshot-content"
        value["relations"].sort(key=lambda r: (r["source_id"], r["target_id"], r["kind"]))
        value["document"]["dictionary_version"] = "snapshot-" + digest(value)
        return encode(value, format)
