#!/usr/bin/env python3
"""AI Chewing per-engine shortcuts; no global desktop hotkeys are modified."""
import json
import os
from pathlib import Path
import tempfile

ACTIONS = ('text', 'toggle_simplified_chinese', 'toggle_hsu_keyboard', 'selecting_unlearn_phrase')
DEFAULTS = {'version': 1, 'bindings': [
    {'key': 'Ctrl+F12', 'action': 'toggle_simplified_chinese', 'param': ''},
    {'key': 'Ctrl+Delete', 'action': 'selecting_unlearn_phrase', 'param': ''}]}


def config_path():
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))) / 'ai-chewing/keybindings.json'


def normalize_key(value):
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError('快捷鍵格式不合法')
    aliases = {'ctrl': 'Ctrl', 'control': 'Ctrl', 'shift': 'Shift', 'alt': 'Alt', 'opt': 'Alt', 'option': 'Alt', 'super': 'Super', 'cmd': 'Super', 'command': 'Super'}
    names = {'Esc': 'Escape', 'Enter': 'Return', 'Space': 'space', 'Backspace': 'BackSpace', 'CapsLock': 'Caps_Lock'}
    allowed = {'Escape', 'Return', 'space', 'BackSpace', 'Caps_Lock', 'Tab', 'Delete', 'Home', 'End', 'Left', 'Right', 'Up', 'Down', 'Page_Up', 'Page_Down'} | {'F' + str(i) for i in range(1, 13)}
    modifiers = set()
    key = None
    for item in value.split('+'):
        item = item.strip()
        if item.lower() in aliases:
            modifiers.add(aliases[item.lower()])
        else:
            item = names.get(item, item)
            if key is not None or (item not in allowed and not (len(item) == 1 and 33 <= ord(item) <= 126)):
                raise ValueError('快捷鍵必須包含一個有效按鍵')
            key = item
    if key is None:
        raise ValueError('不能只設定修飾鍵')
    return '+'.join([m for m in ('Ctrl', 'Alt', 'Shift', 'Super') if m in modifiers] + [key])


def validate_document(document):
    if not isinstance(document, dict) or type(document.get('version')) is not int or document['version'] != 1:
        raise ValueError('快捷鍵檔案必須使用 version 1')
    bindings = document.get('bindings')
    if not isinstance(bindings, list) or len(bindings) > 64:
        raise ValueError('快捷鍵數量不合法')
    seen = set()
    for binding in bindings:
        if not isinstance(binding, dict):
            raise ValueError('快捷鍵項目格式不合法')
        key = normalize_key(binding.get('key'))
        if key in seen or binding.get('action') not in ACTIONS:
            raise ValueError('快捷鍵重複或動作不合法')
        param = binding.get('param')
        if not isinstance(param, str) or '\0' in param or len(param.encode()) > 4096:
            raise ValueError('參數不合法')
        seen.add(key)
    return document


def load_document(path=None):
    target = Path(path) if path is not None else config_path()
    if target.is_symlink():
        raise ValueError('不修改符號連結快捷鍵檔案')
    if not target.exists():
        return json.loads(json.dumps(DEFAULTS))
    with target.open('rb') as handle:
        data = handle.read(65537)
    if len(data) > 65536:
        raise ValueError('快捷鍵檔案過大')
    return validate_document(json.loads(data))


def _save_document(document, path=None):
    validate_document(document)
    data = (json.dumps(document, ensure_ascii=False, indent=2) + '\n').encode()
    if len(data) > 65536:
        raise ValueError('快捷鍵檔案過大')
    target = Path(path) if path is not None else config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if target.is_symlink():
        raise ValueError('不修改符號連結快捷鍵檔案')
    if target.exists():
        load_document(target)
        fd, backup = tempfile.mkstemp(prefix=target.name + '.backup-', dir=target.parent)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(target.read_bytes())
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
    from settings_store import configuration_lock
    target = Path(path) if path is not None else config_path()
    with configuration_lock(target.parent):
        return _save_document(document, target)
