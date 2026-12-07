#!/usr/bin/env python3
"""Strict, revision-aware storage for single-letter composition candidates."""
import copy
from dataclasses import dataclass
import json
from pathlib import Path
import string
import unicodedata
import settings_store as store

MAX_BYTES = 65536
MAX_CANDIDATES = 64
LETTERS = string.ascii_lowercase
DEFAULT_PATH = Path(__file__).with_name('letter-variants.default.json')


class LetterVariantsError(ValueError):
    pass


def config_path():
    return store.config_dir() / 'letter-variants.json'


def _require(condition, message):
    if not condition:
        raise LetterVariantsError(message)


def validate_candidate(value):
    _require(isinstance(value, str) and 1 <= len(value) <= 8,
             '每個候選必須包含 1–8 個 Unicode 字元。')
    for char in value:
        code = ord(char)
        _require(not char.isspace() and unicodedata.category(char) not in {'Cc', 'Cs'}
                 and code not in (0xad, 0x61c, 0xfeff)
                 and not (0x200b <= code <= 0x200f or 0x2028 <= code <= 0x202e
                          or 0x2060 <= code <= 0x206f),
                 '候選不可包含空白、控制字元、雙向文字控制或零寬格式字元。')
    _require(len(value.encode('utf-8')) <= 32, '每個候選的 UTF-8 編碼最多 32 bytes。')
    return value


def validate_document(document):
    _require(isinstance(document, dict) and set(document) == {'version', 'enabled', 'letters'},
             '字母候選 JSON 必須只包含 version、enabled、letters。')
    _require(type(document['version']) is int and document['version'] == 1,
             '字母候選只支援 version 1。')
    _require(type(document['enabled']) is bool, 'enabled 必須是 true 或 false。')
    letters = document['letters']
    _require(isinstance(letters, dict) and set(letters) == set(LETTERS),
             'letters 必須完整包含 a–z 共 26 個小寫字母，不可遺漏或新增其他鍵。')
    for letter in LETTERS:
        values = letters[letter]
        _require(isinstance(values, list) and len(values) <= MAX_CANDIDATES,
                 letter.upper() + ' 的候選必須是清單，最多 64 筆；可留空。')
        seen = set()
        for value in values:
            validate_candidate(value)
            _require(value not in seen, letter.upper() + ' 的候選不可重複。')
            seen.add(value)
    return document


def _pairs(items):
    result = {}
    for key, value in items:
        _require(key not in result, 'JSON 不可包含重複欄位。')
        result[key] = value
    return result


def decode(data):
    _require(isinstance(data, bytes) and len(data) <= MAX_BYTES,
             '字母候選檔不可超過 65,536 bytes。')
    try:
        document = json.loads(data.decode('utf-8'), object_pairs_hook=_pairs,
                              parse_constant=lambda _: _require(False, 'JSON 不接受非有限數字。'))
    except (ValueError, UnicodeError, RecursionError) as error:
        if isinstance(error, LetterVariantsError):
            raise
        raise LetterVariantsError('字母候選不是有效的 UTF-8 JSON。') from error
    return copy.deepcopy(validate_document(document))


def encode(document):
    validate_document(document)
    payload = (json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    _require(len(payload) <= MAX_BYTES, '字母候選檔不可超過 65,536 bytes。')
    return payload


def load_defaults(path=None):
    return decode((Path(path) if path is not None else DEFAULT_PATH).read_bytes())


@dataclass
class Snapshot:
    document: object
    revision: object
    error: object = None
    source: str = 'user'
    can_replace: bool = True


def load_snapshot(path=None, defaults_path=None):
    """Invalid data stays on disk. A replacement needs an explicit draft and Save."""
    path = Path(path) if path is not None else config_path()
    try:
        raw = store.read_bytes(path)
    except (OSError, ValueError) as error:
        return Snapshot(None, None, '無法安全讀取字母候選檔，請先檢查檔案或連結：' + str(error),
                        can_replace=False)
    revision = store.revision(raw)
    try:
        document = load_defaults(defaults_path) if raw is None else decode(raw)
        return Snapshot(document, revision, source='default' if raw is None else 'user')
    except (OSError, ValueError) as error:
        return Snapshot(None, revision, '字母候選尚未載入，原檔保留：' + str(error),
                        source='default' if raw is None else 'user')


def save_document(document, expected_revision, path=None):
    path = Path(path) if path is not None else config_path()
    # Match settings_store's emitted bytes before entering its atomic writer.
    encode(document)
    with store.configuration_lock(path.parent):
        return store.save_json(path, copy.deepcopy(document), expected_revision)


def preview_candidates(document, letter, original):
    """The original input is independent of, and precedes, editable candidates."""
    validate_document(document)
    _require(isinstance(letter, str) and len(letter) == 1 and letter in LETTERS, '請選擇 A–Z 字母。')
    _require(original in (letter, letter.upper()), '原輸入必須是目前字母的大小寫。')
    if not document['enabled']:
        return [original]
    return [original] + [value for value in document['letters'][letter] if value != original]


def replace_candidates(document, letter, values):
    _require(isinstance(letter, str) and len(letter) == 1 and letter in LETTERS, '請選擇 A–Z 字母。')
    updated = copy.deepcopy(document)
    updated['letters'][letter] = list(values)
    encode(updated)
    return updated


def candidate_description(value):
    validate_candidate(value)
    return "；".join(f"U+{ord(char):04X} {unicodedata.name(char, '未命名字元')}" for char in value)
