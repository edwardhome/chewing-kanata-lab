#!/usr/bin/env python3
"""Recognize and transactionally update only this package's user registrations."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

PAYLOAD_FILES = {'libai-chewing.so', 'ai-chewing.conf', 'install-preview.py',
                 'UPSTREAM-COPYING', 'corresponding-source.tar.gz', 'README.txt'}
MARKER = '# Managed by AI-Chewing Ubuntu preview '
LABELS = ('addon.conf', 'inputmethod.conf', 'settings.desktop')


def exists(path):
    return path.exists() or path.is_symlink()


def regular_bytes(path, limit=256 * 1024):
    if not exists(path):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        raise ValueError(f'保留無法安全讀取的檔案：{path}') from error
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f'保留非一般檔案：{path}')
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f'保留超過大小限制的檔案：{path}')
    return data


def safe_parents(path, data_root):
    """Reject symlinked destinations below the explicitly chosen XDG root."""
    data_root = Path(data_root)
    try:
        relative = Path(path).relative_to(data_root)
    except ValueError as error:
        raise ValueError('安裝路徑不在指定資料目錄內') from error
    for directory in [data_root, *[data_root.joinpath(*relative.parts[:n])
                                  for n in range(1, len(relative.parts))]]:
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise ValueError(f'保留非一般目錄：{directory}')


def version_key(value):
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-dev\.ubuntu\.(\d+))?', value)
    if not match:
        raise ValueError('保留無法辨識版本的既有註冊')
    major, minor, patch = map(int, match.groups()[:3])
    return major, minor, patch, int(match.group(4) is None), int(match.group(4) or 0)


def paths(data):
    data = Path(data)
    return (data / 'fcitx5/addon/ai-chewing.conf',
            data / 'fcitx5/inputmethod/ai-chewing.conf',
            data / 'applications/ai-chewing-settings.desktop')


def desktop_quote(value):
    raw = str(value).replace('\\', '\\\\').replace('"', '\\"').replace(chr(96), '\\' + chr(96)).replace('$', '\\$').replace('%', '%%')
    return '"' + raw.replace('\\', '\\\\') + '"'


def registration_bytes(data, version, inputmethod):
    base = Path(data) / 'ai-chewing/previews' / version
    resource = base / 'resources'
    marker = MARKER + version + '\n'
    name = 'AI Chewing Ubuntu Preview' if version in ('1.4.0-dev.ubuntu.3', '1.4.0-dev.ubuntu.4') else 'AI Chewing Ubuntu'
    addon = marker + f'[Addon]\nName={name}\nCategory=InputMethod\nType=SharedLibrary\nOnDemand=True\nConfigurable=True\nLibrary={base}/libai-chewing\n\n[Addon/OptionalDependencies]\n0=chttrans\n'
    entry = marker + inputmethod.replace('Icon=fcitx-chewing', 'Icon=' + str(resource / 'icons/hicolor/48x48/apps/fcitx-chewing.png'))
    launcher = marker + '[Desktop Entry]\nType=Application\nName=AI新酷音設定\nComment=鍵盤、F 分層、APP 模式與詞庫\nExec=/usr/bin/python3 -B ' + desktop_quote(resource / 'ai_chewing_settings.py') + '\nIcon=' + str(resource / 'icons/hicolor/48x48/apps/fcitx-chewing.png') + '\nTerminal=false\nCategories=Settings;Utility;\n'
    return tuple(text.encode('utf-8') for text in (addon, entry, launcher))


def verify_previous_bundle(base, version):
    if base.is_symlink() or not base.is_dir():
        raise ValueError('舊版程式目錄不完整或為連結，保留既有註冊')
    manifest = regular_bytes(base / 'SHA256SUMS')
    if manifest is None:
        raise ValueError('找不到舊版校驗清單，保留既有註冊')
    resources = base / 'resources'
    if resources.is_symlink() or not resources.is_dir():
        raise ValueError('舊版資源目錄不完整，保留既有註冊')
    expected = set(PAYLOAD_FILES)
    for file in resources.rglob('*'):
        if file.is_symlink():
            raise ValueError('舊版資源含連結，保留既有註冊')
        if file.is_file():
            expected.add(file.relative_to(base).as_posix())
    seen = set()
    for row in manifest.decode('utf-8').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', row)
        if not match:
            raise ValueError('舊版校驗清單不合法，保留既有註冊')
        digest, name = match.groups()
        if name not in expected or name in seen:
            raise ValueError('舊版校驗清單不完整或重複，保留既有註冊')
        seen.add(name)
        file = base / name
        if file.is_symlink() or not file.is_file():
            raise ValueError('舊版檔案不完整，保留既有註冊')
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError('舊版檔案曾被修改，保留既有註冊')
    if seen != expected:
        raise ValueError('舊版校驗清單不完整，保留既有註冊')
    installer = (base / 'install-preview.py').read_text()
    found = re.search(r"^VERSION\s*=\s*['\"]([^'\"]+)['\"]", installer, re.MULTILINE)
    if not found or found.group(1) != version:
        raise ValueError('舊版程式與註冊版本不一致，保留既有註冊')
    return (base / 'ai-chewing.conf').read_text()


def inspect_registration(data, current_version):
    targets = paths(data)
    for path in targets:
        safe_parents(path, data)
    contents = tuple(regular_bytes(path) for path in targets)
    versions = set()
    for value in contents:
        if value is None:
            continue
        match = re.match(rb'\A# Managed by AI-Chewing Ubuntu preview ([^\n]+)\n', value)
        if not match:
            raise ValueError('已有非本安裝器管理的註冊，未覆寫；請保留原檔後確認來源')
        try:
            versions.add(match.group(1).decode('ascii'))
        except UnicodeDecodeError as error:
            raise ValueError('既有註冊版本無法辨識，未覆寫') from error
    if not versions:
        return None, contents
    if len(versions) != 1:
        raise ValueError('既有註冊版本混合，未覆寫任何檔案')
    previous = versions.pop()
    old_key, new_key = version_key(previous), version_key(current_version)
    if old_key[0] != new_key[0] or old_key > new_key:
        raise ValueError('既有版本較新或無法直接升級，未覆寫任何檔案')
    old_base = Path(data) / 'ai-chewing/previews' / previous
    safe_parents(old_base, data)
    inputmethod = verify_previous_bundle(old_base, previous)
    expected = registration_bytes(data, previous, inputmethod)
    for actual, standard in zip(contents, expected):
        if actual is not None and actual != standard:
            raise ValueError('既有註冊含自訂修改，已保留；請先備份並確認後再安裝')
    return previous, contents


@contextmanager
def installation_lock(data):
    target = Path(data) / 'ai-chewing/.installer.lock'
    safe_parents(target, data)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('安裝鎖不是一般檔案')
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def stage_bundle(source, base, verify):
    safe_parents(base, base.parents[2])
    if exists(base):
        if base.is_symlink() or not base.is_dir():
            raise ValueError('Linked package destination preserved.')
        verify(base)
        if (base / 'SHA256SUMS').read_bytes() != (source / 'SHA256SUMS').read_bytes():
            raise ValueError('Existing different package preserved.')
        return False
    base.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix='.install-', dir=base.parent))
    try:
        for name in PAYLOAD_FILES | {'SHA256SUMS'}:
            shutil.copy2(source / name, temporary / name)
        shutil.copytree(source / 'resources', temporary / 'resources')
        verify(temporary)
        if exists(base):
            raise ValueError('安裝目錄同時被其他程式建立，未覆寫')
        temporary.rename(base)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return True


def atomic_write(path, value, expected):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        if regular_bytes(path) != expected:
            raise ValueError('註冊在安裝期間被其他程式修改，未覆寫')
        if expected is None:
            os.link(temporary, path)
        else:
            os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def install_registration(data, version, previous_version, before, desired):
    targets = paths(data)
    if before == desired:
        return None
    for path, previous in zip(targets, before):
        safe_parents(path, data)
        if regular_bytes(path) != previous:
            raise ValueError('註冊在安裝期間被其他程式修改，未覆寫')
    backup_root = Path(data) / 'ai-chewing/registration-backups'
    safe_parents(backup_root / 'backup', data)
    backup_root.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix=version + '-', dir=backup_root))
    metadata = {'version': 1, 'previous_version': previous_version, 'new_version': version,
                'previous_sha256': {}, 'new_sha256': {}, 'status': 'prepared'}
    for label, old, new in zip(LABELS, before, desired):
        metadata['previous_sha256'][label] = hashlib.sha256(old).hexdigest() if old is not None else None
        metadata['new_sha256'][label] = hashlib.sha256(new).hexdigest()
        if old is not None:
            with (backup / label).open('xb') as stream:
                stream.write(old)
                stream.flush()
                os.fsync(stream.fileno())
    receipt = backup / 'transaction.json'
    atomic_write(receipt, (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode(), None)
    written = []
    try:
        for path, old, new in zip(targets, before, desired):
            if old == new:
                continue
            atomic_write(path, new, old)
            written.append((path, old, new))
        metadata['status'] = 'complete'
        atomic_write(receipt, (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode(), regular_bytes(receipt))
    except Exception as error:
        problems = []
        for path, old, new in reversed(written):
            try:
                if old is None:
                    if regular_bytes(path) != new:
                        raise ValueError('較新的註冊已保留')
                    path.unlink()
                else:
                    atomic_write(path, old, new)
            except Exception as restore_error:
                problems.append(str(restore_error))
        metadata['status'] = 'rollback-conflict' if problems else 'rolled-back'
        try:
            atomic_write(receipt, (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode(), regular_bytes(receipt))
        except Exception:
            problems.append('無法更新回復狀態，原始備份仍保留')
        raise ValueError('註冊更新失敗；' + ('部分檔案另有變動，請核對備份' if problems else '原註冊已回復') +
                         f'。備份：{backup}。原因：{error}') from error
    return backup
