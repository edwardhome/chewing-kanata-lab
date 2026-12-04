#!/usr/bin/env python3
"""Validated, conflict-aware storage for the Linux preferences application."""
import hashlib
import fcntl
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import tempfile

MAX_BYTES = 4 * 1024 * 1024


def config_dir():
    root = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config')))
    if not root.is_absolute():
        raise ValueError('XDG_CONFIG_HOME 必須是絕對路徑')
    return root / 'ai-chewing'


def data_dir():
    root = Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share')))
    if not root.is_absolute():
        raise ValueError('XDG_DATA_HOME 必須是絕對路徑')
    return root / 'ai-chewing'


def read_bytes(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('保留符號連結，不讀寫此設定檔')
    if not path.exists():
        return None
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('設定路徑不是一般檔案')
    with path.open('rb') as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('設定檔超過大小限制')
    return data


def revision(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def load_json(path, fallback):
    data = read_bytes(path)
    return (json.loads(data) if data is not None else fallback), revision(data)


def _save_json(path, document, expected):
    """Do not overwrite a concurrent edit; retain the exact old bytes for recovery."""
    path = Path(path)
    payload = (json.dumps(document, ensure_ascii=False, indent=2) + '\n').encode()
    if len(payload) > MAX_BYTES:
        raise ValueError('設定超過大小限制')
    path.parent.mkdir(parents=True, exist_ok=True)
    old = read_bytes(path)
    if revision(old) != expected:
        raise ValueError('設定已被其他視窗修改，請重新載入後再套用')
    backup = None
    if old is not None:
        fd, backup = tempfile.mkstemp(prefix=path.name + '.backup-', dir=path.parent)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(old)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if revision(read_bytes(path)) != expected:
            raise ValueError('設定在寫入前發生變動，已保留原檔')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return revision(payload), backup


def validate_mappings(values, defaults):
    if not isinstance(values, dict):
        raise ValueError('F 分層必須是按鍵映射表')
    allowed = {str(row['key']) for row in defaults}
    for key, output in values.items():
        if key not in allowed or not isinstance(output, str):
            raise ValueError('不支援的 F 分層按鍵')
        if len(output) > 1 or any(ord(c) < 32 or 127 <= ord(c) <= 159 or 0xd800 <= ord(c) <= 0xdfff for c in output):
            raise ValueError('每個按鍵只能輸入一個非控制字元，或留空使用原按鍵')
    return values


def validate_engineering(document):
    if not isinstance(document, dict) or (type(document.get('version')) is not int or document.get('version') != 1) or not isinstance(document.get('terms'), list):
        raise ValueError('工程詞彙格式必須是 version 1 和 terms 清單')
    if len(document['terms']) > 10000:
        raise ValueError('工程詞彙最多 10000 筆')
    ids = set()
    for term in document['terms']:
        if not isinstance(term, dict):
            raise ValueError('詞條格式錯誤')
        for key in ('id', 'category', 'annotation'):
            if not isinstance(term.get(key), str) or len(term[key]) > 1024:
                raise ValueError('詞條欄位格式錯誤：' + key)
        if not term['id'] or term['id'] in ids:
            raise ValueError('詞條 ID 不可空白或重複')
        ids.add(term['id'])
        for key in ('aliases', 'outputs'):
            values = term.get(key)
            if not isinstance(values, list) or not values or len(values) > 64 or any(not isinstance(v, str) or not v or len(v) > 256 or any(ord(c) < 32 for c in v) for v in values):
                raise ValueError('詞條輸入碼或候選文字不合法')
    return document


def restore_bytes(path, previous, expected):
    """Rollback only our exact write; never overwrite a later external edit."""
    path = Path(path)
    if revision(read_bytes(path)) != expected:
        raise ValueError('設定已被其他程式修改，未覆蓋較新的內容')
    if previous is None:
        path.unlink()
        return
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '-restore-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(previous)
            handle.flush()
            os.fsync(handle.fileno())
        if revision(read_bytes(path)) != expected:
            raise ValueError('回復前設定已變動，已保留較新的內容')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def export_bytes(path, payload):
    """An explicit export keeps the previous file intact until all bytes are durable."""
    path = Path(path)
    if path.is_symlink():
        raise ValueError('不覆寫符號連結')
    if path.exists() and not path.is_file():
        raise ValueError('匯出目的地不是一般檔案')
    old = path.read_bytes() if path.exists() else None
    expected = revision(old)
    backup = None
    if old is not None:
        fd, backup = tempfile.mkstemp(prefix=path.name + '.backup-', dir=path.parent)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(old)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '-export-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if path.is_symlink() or revision(path.read_bytes() if path.exists() else None) != expected:
            raise ValueError('匯出目的地已被修改，未覆寫較新的內容')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return backup


@contextmanager
def file_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


@contextmanager
def configuration_lock(root=None):
    with file_lock((Path(root) if root is not None else config_dir()) / '.settings.lock'):
        yield


def save_json(path, document, expected):
    path = Path(path)
    with file_lock(path.with_name('.' + path.name + '.lock')):
        return _save_json(path, document, expected)
