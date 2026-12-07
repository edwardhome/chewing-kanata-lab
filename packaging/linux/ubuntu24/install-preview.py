#!/usr/bin/env python3
"""Explicit user-local install/remove; never switches or restarts Fcitx5."""
from pathlib import Path
import hashlib
import os
import platform
import re
import shutil
import sys
sys.dont_write_bytecode = True

VERSION = '1.6.0-dev.ubuntu.1'
REQUIRED_FILES = {
    'libai-chewing.so', 'ai-chewing.conf', 'install-preview.py',
    'UPSTREAM-COPYING', 'corresponding-source.tar.gz', 'README.txt',
}


def exists(path):
    return path.exists() or path.is_symlink()


def verify_bundle(src):
    seen = set()
    resources = src / 'resources'
    if not resources.is_dir() or resources.is_symlink():
        raise SystemExit('Missing or linked resources.')
    resource_files = set()
    for path in resources.rglob('*'):
        if path.is_symlink():
            raise SystemExit('Linked resource rejected.')
        if path.is_file():
            resource_files.add(path.relative_to(src).as_posix())
    required = REQUIRED_FILES | resource_files
    if not {'resources/engineering-terms.json', 'resources/check_update.py',
            'resources/panel_setup.py', 'resources/installer_state.py', 'resources/kimpanel/manifest.json',
            'resources/kimpanel/kimpanel-83.zip', 'resources/kimpanel/kimpanel-92.zip',
            'resources/kimpanel/source-83.tar.gz', 'resources/kimpanel/source-92.tar.gz',
            'resources/kimpanel/COPYING', 'resources/kimpanel/NOTICE.txt',
            'resources/ai_chewing_settings.py', 'resources/settings_store.py',
            'resources/f-layer-defaults.json', 'resources/app_rules.py',
            'resources/app-rules.default.json', 'resources/runtime_capabilities.py',
            'resources/managed_lexicon_ui.py', 'resources/ai_chewing_lexicon.py',
            'resources/keybindings.py', 'resources/keybindings_ui.py',
            'resources/engineering_exchange.py', 'resources/desktop_actions.py', 'resources/SHORTCUTS.txt',
            'resources/letter_variants.py', 'resources/letter_variants_ui.py',
            'resources/letter-variants.default.json', 'resources/LETTER_VARIANTS.txt',
            'resources/XKEYBOARD-CONFIG-COPYRIGHT.txt',
            'resources/common-english/words.tsv', 'resources/common-english/manifest.json',
            'resources/common-english/README.md', 'resources/common-english/SCOWL-Copyright.txt',
            'resources/common-english/wordfreq-LICENSE.txt', 'resources/common-english/wordfreq-NOTICE.md',
            'resources/common-english/CC-BY-SA-4.0.txt'} <= resource_files:
        raise SystemExit('Incomplete feature resources.')
    for line in (src / 'SHA256SUMS').read_text().splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match:
            raise SystemExit('Invalid checksum manifest.')
        digest, name = match.groups()
        if name not in required or name in seen:
            raise SystemExit('Unexpected or duplicate manifest file.')
        seen.add(name)
        path = src / name
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f'Missing or linked bundle file: {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f'Checksum mismatch: {name}')
    if seen != required:
        raise SystemExit('Incomplete checksum manifest.')


if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'amd64'):
    raise SystemExit('This package requires Linux AMD64.')
if os.geteuid() == 0:
    raise SystemExit('Run as your desktop user, without sudo.')
args = sys.argv[1:]
skip_panel = '--skip-desktop-panel' in args
if skip_panel:
    args.remove('--skip-desktop-panel')
mode = args[0] if len(args) == 1 else ''
if mode not in ('install', 'remove', 'check', 'panel') or (skip_panel and mode not in ('install', 'check')):
    raise SystemExit('Usage: python3 install-preview.py install|remove|check|panel [--skip-desktop-panel]')
home = Path.home()
data = Path(os.environ.get('XDG_DATA_HOME', str(home / '.local/share')))
if not data.is_absolute():
    raise SystemExit('XDG_DATA_HOME must be absolute.')
if '\n' in str(data) or '\r' in str(data):
    raise SystemExit('Unsupported data path.')
base = data / 'ai-chewing/previews' / VERSION
addon = data / 'fcitx5/addon/ai-chewing.conf'
entry = data / 'fcitx5/inputmethod/ai-chewing.conf'
launcher = data / 'applications/ai-chewing-settings.desktop'
marker = f'# Managed by AI-Chewing Ubuntu preview {VERSION}\n'

# Explicit removal still only accepts this exact version's registrations.
if mode == 'remove':
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'resources'))
    import installer_state as registration
    try:
        with registration.installation_lock(data):
            for path in (addon, entry, launcher):
                registration.safe_parents(path, data)
                content = registration.regular_bytes(path)
                if content is not None and not content.startswith(marker.encode()):
                    raise ValueError(f'Refusing to remove unmanaged file: {path}')
            for path in (addon, entry, launcher):
                if exists(path):
                    path.unlink()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
    print('AI Chewing registration removed. Dictionary, settings, binaries and shared Kimpanel retained. Restart Fcitx5 yourself when ready.')
    raise SystemExit(0)

src = Path(__file__).resolve().parent
verify_bundle(src)
try:
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
except (ImportError, ValueError):
    raise SystemExit('設定界面需要 python3-gi 和 gir1.2-gtk-3.0；請先安裝依賴，再更新輸入法。')
sys.path.insert(0, str(src / 'resources'))
import panel_setup
import installer_state as registration
try:
    panel_plan = ({'status': 'skipped', 'message': '已明確略過桌面面板設定。'}
                  if skip_panel else panel_setup.prepare(src / 'resources', force=mode == 'panel'))
except Exception as error:
    raise SystemExit('桌面面板檢查未完成：' + str(error))
print('面板預計處理：' + panel_plan['message'] + ('（此檢查未執行）' if mode == 'check' else ''))
if mode == 'check':
    try:
        previous_version, _ = registration.inspect_registration(data, VERSION)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
    print('目前註冊版本：' + (previous_version or '尚未註冊'))
    if previous_version and previous_version != VERSION:
        print(f'可直接升級 {previous_version} → {VERSION}；舊版程式、設定與詞庫保留。')
    print('Package and GTK dependencies verified. No installed files were changed.')
    print('此檢查不代表目前已啟用；安裝並重新啟動 Fcitx5 後，請選擇 AI新酷音（Ubuntu）。')
    raise SystemExit(0)
if mode == 'panel':
    try:
        print(panel_setup.apply(panel_plan)['message'])
    except Exception as error:
        raise SystemExit(str(error))
    raise SystemExit(0)
try:
    with registration.installation_lock(data):
        previous_version, previous = registration.inspect_registration(data, VERSION)
        registration.stage_bundle(src, base, verify_bundle)
        try:
            panel_result = panel_setup.apply(panel_plan)
        except Exception as error:
            raise ValueError('面板設定未完成，原輸入法註冊保持不變；可直接重試安裝。\n' + str(error)) from error
        desired = registration.registration_bytes(data, VERSION, (src / 'ai-chewing.conf').read_text())
        backup = registration.install_registration(data, VERSION, previous_version, previous, desired)
except (OSError, ValueError) as error:
    raise SystemExit(str(error))
if previous_version == VERSION and backup is None:
    print(f'AI新酷音 {VERSION} 已安裝且完整；已保留原有設定。')
elif previous_version:
    print(f'已升級 AI新酷音 {previous_version} → {VERSION}。舊版程式、設定與詞庫保留。')
else:
    print(f'已安裝 AI新酷音 {VERSION}。輸入法尚未啟動或重新啟動。')
if backup:
    print('註冊備份：' + str(backup))
print('輸入法尚未重新啟動。請儲存工作後自行重新啟動 Fcitx5，或登出再登入。')
print('請在 Fcitx5 設定加入並選擇 AI新酷音（Ubuntu）；一般新酷音是不同的輸入法項目。')
print('請在應用程式選單開啟「AI新酷音設定」，管理鍵盤、F 分層、APP 規則與詞庫。')
print(panel_result['message'])
