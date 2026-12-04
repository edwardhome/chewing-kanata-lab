#!/usr/bin/env python3
"""Maintain exact Fcitx program rules without reading titles or typed text."""
import argparse
import configparser
import json
import os
from pathlib import Path
import shlex
import stat
import tempfile

MAX_BYTES = 1048576
MAX_RULES = 256
DEFAULTS = Path(__file__).with_name('app-rules.default.json')


def config_path():
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))) / 'ai-chewing/app-rules.json'


def normalize_app_id(value):
    value = value.strip()
    if not value or len(value.encode()) > 256 or '..' in value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('無效的 APP ID')
    value = value.replace('\\', '/').rsplit('/', 1)[-1].strip().lower()
    if value.endswith('.desktop'):
        value = value[:-8]
    if not value:
        raise ValueError('APP ID 不可為空白')
    return value


def validate_document(document):
    if not isinstance(document, dict) or type(document.get('version')) is not int or document['version'] != 1:
        raise ValueError('規則必須使用 version 1')
    rules = document.get('rules')
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        raise ValueError('規則數量不合法')
    seen = set()
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get('app_id'), str):
            raise ValueError('缺少 APP ID')
        app_id = normalize_app_id(rule['app_id'])
        name = rule.get('display_name')
        if not isinstance(name, str) or not name.strip() or len(name.strip().encode()) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in name.strip()):
            raise ValueError('顯示名稱不合法')
        if rule.get('mode') not in ('english', 'bopomofo') or app_id in seen:
            raise ValueError('模式不合法或 APP ID 重複')
        seen.add(app_id)
    return document


def read_document(path):
    with Path(path).open('rb') as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('規則檔超過大小限制')
    return validate_document(json.loads(raw))


def load_document(path=None):
    """Missing user file uses bundled defaults; existing invalid data is never replaced."""
    target = Path(path) if path is not None else config_path()
    if target.is_symlink():
        raise ValueError('不修改符號連結規則檔')
    if target.exists():
        return read_document(target)
    return read_document(DEFAULTS)


def _save_document(document, path=None):
    """Validate, preserve a unique backup, then atomically replace a regular file."""
    validate_document(document)
    data = (json.dumps(document, ensure_ascii=False, indent=2) + '\n').encode()
    if len(data) > MAX_BYTES:
        raise ValueError('規則檔超過大小限制')
    target = Path(path) if path is not None else config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if target.is_symlink():
        raise ValueError('不修改符號連結規則檔')
    if target.exists():
        if not stat.S_ISREG(target.stat().st_mode):
            raise ValueError('規則路徑不是一般檔案')
        read_document(target)  # Fail closed for malformed user data.
        old = target.read_bytes()
        fd, name = tempfile.mkstemp(prefix=target.name + '.backup-', dir=target.parent)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(old)
        backup = name
    fd, name = tempfile.mkstemp(prefix='.' + target.name + '-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return backup


def save_document(document, path=None):
    import settings_store
    target = Path(path) if path is not None else config_path()
    with settings_store.configuration_lock(target.parent):
        return _save_document(document, path)


def set_rule(app_id, mode, display_name=None, path=None):
    import settings_store
    target = Path(path) if path is not None else config_path()
    with settings_store.configuration_lock(target.parent):
        app_id = normalize_app_id(app_id)
        document = load_document(target)
        for rule in document['rules']:
            if normalize_app_id(rule['app_id']) == app_id:
                rule['mode'] = mode
                if display_name is not None:
                    rule['display_name'] = display_name
                break
        else:
            document['rules'].append({'app_id': app_id, 'display_name': display_name or app_id, 'mode': mode})
        return _save_document(document, target)


def remove_rule(app_id, path=None):
    import settings_store
    target = Path(path) if path is not None else config_path()
    with settings_store.configuration_lock(target.parent):
        app_id = normalize_app_id(app_id)
        document = load_document(target)
        document['rules'] = [r for r in document['rules'] if normalize_app_id(r['app_id']) != app_id]
        return _save_document(document, target)


def running_programs(proc_root=Path('/proc')):
    """Same-user executable names only; never inspect cmdline, titles or content."""
    programs = set()
    for entry in proc_root.iterdir():
        try:
            if entry.name.isdigit() and entry.stat().st_uid == os.getuid():
                programs.add(normalize_app_id((entry / 'comm').read_text().strip()))
        except (OSError, ValueError):
            continue
    return programs


def list_applications(include_running=True, directories=None):
    """GUI API: rows have app_id, display_name, running, executable, desktop_file."""
    if directories is None:
        roots = [os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share'))]
        roots += os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':')
        directories = [Path(root) / 'applications' for root in roots]
    running = running_programs() if include_running else set()
    result = {}
    for directory in directories:
        for path in sorted(Path(directory).glob('*.desktop')):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding='utf-8')
                row = parser['Desktop Entry']
                app_id = normalize_app_id(path.stem)
                if app_id in result or row.get('Type') != 'Application' or row.get('Hidden', '').lower() == 'true':
                    continue
                name = row.get('Name[zh_TW]') or row.get('Name[zh_Hant]') or row.get('Name') or app_id
                args = shlex.split(row.get('Exec', ''))
                exe = normalize_app_id(args[0]) if args else ''
                result[app_id] = {'app_id': app_id, 'display_name': name, 'running': app_id in running or exe in running, 'executable': exe, 'desktop_file': str(path)}
            except (OSError, ValueError, KeyError, configparser.Error):
                continue
    known = set(result) | {r['executable'] for r in result.values()}
    for app_id in sorted(running - known):
        result[app_id] = {'app_id': app_id, 'display_name': app_id, 'running': True, 'executable': app_id, 'desktop_file': ''}
    return sorted(result.values(), key=lambda r: (not r['running'], r['display_name'].casefold(), r['app_id']))


def main():
    parser = argparse.ArgumentParser(description='AI新酷音 APP 預設輸入模式；切換至其他 APP 再回來後套用。')
    parser.add_argument('--file', type=Path, help='選用規則檔路徑')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    sub.add_parser('applications')
    edit = sub.add_parser('set')
    edit.add_argument('app_id')
    edit.add_argument('mode', choices=['english', 'bopomofo'])
    edit.add_argument('--name')
    remove = sub.add_parser('remove')
    remove.add_argument('app_id')
    args = parser.parse_args()
    try:
        if args.command == 'list':
            print(json.dumps(load_document(args.file), ensure_ascii=False, indent=2))
        elif args.command == 'applications':
            print(json.dumps(list_applications(), ensure_ascii=False, indent=2))
        else:
            backup = set_rule(args.app_id, args.mode, args.name, args.file) if args.command == 'set' else remove_rule(args.app_id, args.file)
            print('規則已儲存；切換至其他 APP 再回來後套用。')
            if backup:
                print('舊設定備份：' + backup)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
