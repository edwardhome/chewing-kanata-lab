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

VERSION = '1.5.1'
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
            'resources/panel_setup.py', 'resources/kimpanel/manifest.json',
            'resources/kimpanel/kimpanel-83.zip', 'resources/kimpanel/kimpanel-92.zip',
            'resources/kimpanel/source-83.tar.gz', 'resources/kimpanel/source-92.tar.gz',
            'resources/kimpanel/COPYING', 'resources/kimpanel/NOTICE.txt',
            'resources/ai_chewing_settings.py', 'resources/settings_store.py',
            'resources/f-layer-defaults.json', 'resources/app_rules.py',
            'resources/app-rules.default.json', 'resources/runtime_capabilities.py',
            'resources/managed_lexicon_ui.py', 'resources/ai_chewing_lexicon.py',
            'resources/keybindings.py', 'resources/keybindings_ui.py',
            'resources/engineering_exchange.py', 'resources/desktop_actions.py', 'resources/SHORTCUTS.txt',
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

# Validate every target before deleting any registration. Never follow links.
if mode == 'remove':
    for path in (addon, entry, launcher):
        if exists(path) and (path.is_symlink() or not path.is_file()
                             or not path.read_text().startswith(marker)):
            raise SystemExit(f'Refusing to remove unmanaged file: {path}')
    for path in (addon, entry, launcher):
        if path.exists():
            path.unlink()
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
try:
    panel_plan = ({'status': 'skipped', 'message': '已明確略過桌面面板設定。'}
                  if skip_panel else panel_setup.prepare(src / 'resources', force=mode == 'panel'))
except Exception as error:
    raise SystemExit('桌面面板檢查未完成：' + str(error))
print(panel_plan['message'])
if mode == 'check':
    print('Package and GTK dependencies verified. No installed files were changed.')
    raise SystemExit(0)
if mode == 'panel':
    try:
        print(panel_setup.apply(panel_plan)['message'])
    except Exception as error:
        raise SystemExit(str(error))
    raise SystemExit(0)
for path in (addon, entry, launcher):
    if exists(path):
        raise SystemExit(f'Existing registration preserved: {path}. Remove the old registration with its original installer first.')
library = base / 'libai-chewing.so'
resource_target = base / 'resources'
if base.is_symlink() or library.is_symlink() or resource_target.is_symlink():
    raise SystemExit('Linked package destination preserved.')
if exists(base):
    if not base.is_dir() or not library.is_file() or library.read_bytes() != (src / library.name).read_bytes():
        raise SystemExit('Existing different package preserved.')
    if not resource_target.is_dir():
        raise SystemExit('Existing package missing resources; preserved for inspection.')
    verify_bundle(base)
    if (base / 'SHA256SUMS').read_bytes() != (src / 'SHA256SUMS').read_bytes():
        raise SystemExit('Existing different package resources preserved.')
else:
    base.mkdir(parents=True)
    for name in REQUIRED_FILES | {'SHA256SUMS'}:
        shutil.copy2(src / name, base / name)
    shutil.copytree(src / 'resources', resource_target)
try:
    panel_result = panel_setup.apply(panel_plan)
except Exception as error:
    raise SystemExit('面板設定未完成，尚未建立新酷音註冊；可直接重試安裝。\n' + str(error))
addon.parent.mkdir(parents=True, exist_ok=True)
entry.parent.mkdir(parents=True, exist_ok=True)
launcher.parent.mkdir(parents=True, exist_ok=True)
addon_text = marker + f'[Addon]\nName=AI Chewing Ubuntu\nCategory=InputMethod\nType=SharedLibrary\nOnDemand=True\nConfigurable=True\nLibrary={base}/libai-chewing\n\n[Addon/OptionalDependencies]\n0=chttrans\n'
def desktop_quote(value):
    raw = str(value).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
    return '"' + raw.replace('\\', '\\\\') + '"'

launcher_text = marker + '[Desktop Entry]\nType=Application\nName=AI新酷音設定\nComment=鍵盤、F 分層、APP 模式與詞庫\nExec=/usr/bin/python3 -B ' + desktop_quote(resource_target / 'ai_chewing_settings.py') + '\nIcon=' + str(resource_target / 'icons/hicolor/48x48/apps/fcitx-chewing.png') + '\nTerminal=false\nCategories=Settings;Utility;\n'
created = []
try:
    # Exclusive creation protects files that appeared after the preflight.
    for path, content in ((addon, addon_text), (entry, marker + (src / 'ai-chewing.conf').read_text().replace('Icon=fcitx-chewing', 'Icon=' + str(resource_target / 'icons/hicolor/48x48/apps/fcitx-chewing.png'))), (launcher, launcher_text)):
        with path.open('x') as stream:
            created.append(path)
            stream.write(content)
except OSError:
    for path in created:
        path.unlink()
    raise
print('Registered AI Chewing Ubuntu 1.5.1. No input method was started or restarted.')
print('When ready, restart your Fcitx5 session and add AI Chewing (Ubuntu) using Fcitx5 configuration.')
print('Open AI新酷音設定 from the applications menu to manage keyboard, F layer, app rules and dictionaries.')

print(panel_result['message'])
