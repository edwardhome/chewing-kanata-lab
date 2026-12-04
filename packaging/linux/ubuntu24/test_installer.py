"""Exercise the installer only in copied bundles and disposable HOME directories."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


if len(sys.argv) != 2:
    raise SystemExit('Usage: python3 test_installer.py /path/to/bundle/install-preview.py')
SOURCE_INSTALLER = Path(sys.argv.pop()).resolve()
BUNDLE_FILES = (
    'libai-chewing.so', 'ai-chewing.conf', 'install-preview.py',
    'UPSTREAM-COPYING', 'corresponding-source.tar.gz', 'README.txt',
    'SHA256SUMS',
)
version_match = re.search(r"VERSION\s*=\s*['\"]([^'\"]+)['\"]", SOURCE_INSTALLER.read_text())
if not version_match:
    raise SystemExit('The installer must declare its VERSION for this package test.')
VERSION = version_match.group(1)
SENTINEL = b'synthetic dictionary: never overwrite or remove'


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ckai-installer-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = self.root / 'bundle'
        self.bundle.mkdir()
        for name in BUNDLE_FILES:
            shutil.copy2(SOURCE_INSTALLER.parent / name, self.bundle / name)
        shutil.copytree(SOURCE_INSTALLER.parent / 'resources', self.bundle / 'resources')
        self.home = self.root / 'home'
        self.home.mkdir()
        self.data = self.home / 'data'
        self.config = self.home / 'config'
        # GTK import may initialize a runtime cache; keep it outside installed
        # HOME/data/config snapshots while retaining it inside this fixture.
        self.cache = self.root / 'runtime-cache'
        self.cache.mkdir()
        self.env = dict(os.environ, XDG_CURRENT_DESKTOP='', XDG_SESSION_DESKTOP='', DBUS_SESSION_BUS_ADDRESS='', HOME=str(self.home), XDG_DATA_HOME=str(self.data),
                        XDG_CONFIG_HOME=str(self.config), XDG_CACHE_HOME=str(self.cache))
        self.addon = self.data / 'fcitx5/addon/ai-chewing.conf'
        self.entry = self.data / 'fcitx5/inputmethod/ai-chewing.conf'
        self.launcher = self.data / 'applications/ai-chewing-settings.desktop'
        self.base = self.data / 'ai-chewing/previews' / VERSION
        self.dictionary = self.data / 'ai-chewing/userphrase.sqlite'
        self.native_dictionary = self.data / 'ai-chewing/userphrase.dat'
        self.dictionary.parent.mkdir(parents=True)
        self.dictionary.write_bytes(SENTINEL)
        self.native_dictionary.write_bytes(SENTINEL)

    def run_installer(self, mode, success=True, python_flags=()):
        result = subprocess.run(
            [sys.executable, *python_flags, str(self.bundle / 'install-preview.py'), mode],
            env=self.env, capture_output=True, text=True,
        )
        output = result.stdout + result.stderr
        if success:
            self.assertEqual(result.returncode, 0, output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
        self.assertEqual(self.dictionary.read_bytes(), SENTINEL)
        self.assertEqual(self.native_dictionary.read_bytes(), SENTINEL)
        return result

    def assert_no_registration(self):
        for path in (self.addon, self.entry, self.launcher):
            self.assertFalse(path.exists() or path.is_symlink(), str(path))

    def manifest_lines(self):
        return (self.bundle / 'SHA256SUMS').read_text().splitlines()

    def write_manifest(self, lines):
        (self.bundle / 'SHA256SUMS').write_text('\n'.join(lines) + '\n')

    def home_snapshot(self):
        return {str(p.relative_to(self.home)): ('link', os.readlink(p)) if p.is_symlink()
                else ('file', p.read_bytes()) if p.is_file() else ('directory',)
                for p in self.home.rglob('*')}

    def test_check_is_read_only(self):
        before = self.home_snapshot()
        result = self.run_installer('check')
        self.assertIn('No installed files were changed', result.stdout)
        self.assertEqual(self.home_snapshot(), before)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_check_preserves_existing_installation(self):
        self.run_installer('install')
        before = self.home_snapshot()
        self.run_installer('check')
        self.assertEqual(self.home_snapshot(), before)

    def test_check_rejects_corruption_without_writes(self):
        with (self.bundle / 'libai-chewing.so').open('ab') as out:
            out.write(b'synthetic corruption')
        before = self.home_snapshot()
        self.run_installer('check', success=False)
        self.assertEqual(self.home_snapshot(), before)
        self.assertFalse(self.base.exists())

    def test_check_missing_gtk_is_actionable_and_read_only(self):
        before = self.home_snapshot()
        result = self.run_installer('check', success=False, python_flags=('-S',))
        self.assertIn('python3-gi', result.stdout + result.stderr)
        self.assertIn('gir1.2-gtk-3.0', result.stdout + result.stderr)
        self.assertEqual(self.home_snapshot(), before)

    def test_required_resources_cannot_be_omitted_even_with_matching_manifest(self):
        # Independent package contract: omitting a file and its checksum must fail.
        names = (
            'engineering-terms.json', 'check_update.py', 'ai_chewing_settings.py',
            'panel_setup.py', 'kimpanel/manifest.json', 'kimpanel/kimpanel-83.zip',
            'kimpanel/kimpanel-92.zip', 'kimpanel/source-83.tar.gz', 'kimpanel/source-92.tar.gz',
            'kimpanel/COPYING', 'kimpanel/NOTICE.txt',
            'settings_store.py', 'f-layer-defaults.json', 'app_rules.py',
            'app-rules.default.json', 'runtime_capabilities.py', 'managed_lexicon_ui.py',
            'ai_chewing_lexicon.py', 'keybindings.py', 'keybindings_ui.py',
            'engineering_exchange.py', 'desktop_actions.py', 'SHORTCUTS.txt', 'XKEYBOARD-CONFIG-COPYRIGHT.txt',
            'common-english/words.tsv', 'common-english/manifest.json',
            'common-english/README.md', 'common-english/SCOWL-Copyright.txt',
            'common-english/wordfreq-LICENSE.txt', 'common-english/wordfreq-NOTICE.md',
            'common-english/CC-BY-SA-4.0.txt',
        )
        original_manifest = self.manifest_lines()
        before = self.home_snapshot()
        for name in names:
            with self.subTest(resource=name):
                resource = self.bundle / 'resources' / name
                content = resource.read_bytes()
                resource.unlink()
                self.write_manifest([line for line in original_manifest
                                     if not line.endswith('  resources/' + name)])
                try:
                    for mode in ('check', 'install'):
                        result = self.run_installer(mode, success=False)
                        self.assertIn('Incomplete feature resources', result.stdout + result.stderr)
                        self.assertEqual(self.home_snapshot(), before)
                        self.assertFalse(self.base.exists())
                finally:
                    resource.write_bytes(content)
                    self.write_manifest(original_manifest)

    def test_settings_launcher_install_and_remove(self):
        self.run_installer('install')
        self.assertTrue(self.launcher.is_file())
        contents = self.launcher.read_text()
        self.assertIn('Name=AI新酷音設定', contents)
        self.assertIn('ai_chewing_settings.py', contents)
        self.assertIn('Terminal=false', contents)
        self.run_installer('remove')
        self.assertFalse(self.launcher.exists())

    def test_unmanaged_settings_launcher_preserved(self):
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text('unmanaged launcher')
        self.run_installer('install', success=False)
        self.assertFalse(self.addon.exists())
        self.assertEqual(self.launcher.read_text(), 'unmanaged launcher')
        self.run_installer('remove', success=False)
        self.assertEqual(self.launcher.read_text(), 'unmanaged launcher')

    def test_isolated_install(self):
        self.run_installer('install')
        self.assertTrue(self.addon.is_file())
        self.assertTrue(self.entry.is_file())
        self.assertEqual((self.base / 'libai-chewing.so').read_bytes(),
                         (self.bundle / 'libai-chewing.so').read_bytes())
        self.assertFalse((self.home / '.chewing').exists())
        self.assertFalse((self.data / 'chewing').exists())

    def test_feature_resources_installed_and_private_terms_preserved(self):
        private = self.data / 'ai-chewing/engineering-terms.user.json'
        private.write_text('synthetic private terms')
        self.run_installer('install')
        self.assertEqual((self.base / 'resources/engineering-terms.json').read_bytes(),
                         (self.bundle / 'resources/engineering-terms.json').read_bytes())
        self.assertEqual(private.read_text(), 'synthetic private terms')
        self.assertIn(str(self.base / 'resources/icons'), self.entry.read_text())

    def test_tampered_resource_rejected(self):
        (self.bundle / 'resources/engineering-terms.json').write_text('{}')
        self.run_installer('install', success=False)
        self.assert_no_registration()

    def test_missing_resource_manifest_entry_rejected(self):
        self.write_manifest([line for line in self.manifest_lines()
                             if not line.endswith('resources/engineering-terms.json')])
        self.run_installer('install', success=False)
        self.assert_no_registration()

    def test_linked_resource_rejected(self):
        resource = self.bundle / 'resources/engineering-terms.json'
        resource.unlink()
        resource.symlink_to(self.dictionary)
        self.run_installer('install', success=False)
        self.assert_no_registration()

    def test_absolute_loader_path(self):
        self.run_installer('install')
        self.assertIn('Library=' + str(self.base / 'libai-chewing') + '\n',
                      self.addon.read_text())

    def test_duplicate_registration_preserved(self):
        self.run_installer('install')
        saved = {p: p.read_bytes() for p in (self.addon, self.entry)}
        self.run_installer('install', success=False)
        for path, content in saved.items():
            self.assertEqual(path.read_bytes(), content)

    def test_remove_preserves_dictionary_settings_and_binary(self):
        self.run_installer('install')
        setting = self.config / 'fcitx5/conf/ai-chewing.conf'
        setting.parent.mkdir(parents=True)
        setting.write_text('synthetic settings\n')
        library = (self.base / 'libai-chewing.so').read_bytes()
        self.run_installer('remove')
        self.assert_no_registration()
        self.assertEqual(setting.read_text(), 'synthetic settings\n')
        self.assertEqual((self.base / 'libai-chewing.so').read_bytes(), library)

    def test_unmanaged_registration_preserved(self):
        self.addon.parent.mkdir(parents=True)
        self.addon.write_text('unmanaged\n')
        self.run_installer('remove', success=False)
        self.assertEqual(self.addon.read_text(), 'unmanaged\n')

    def test_empty_manifest_rejected(self):
        self.write_manifest([])
        self.run_installer('install', success=False)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_missing_manifest_entry_rejected(self):
        self.write_manifest(self.manifest_lines()[1:])
        self.run_installer('install', success=False)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_duplicate_manifest_entry_rejected(self):
        lines = self.manifest_lines()
        self.write_manifest(lines + [lines[0]])
        self.run_installer('install', success=False)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_tampered_payload_rejected(self):
        with (self.bundle / 'libai-chewing.so').open('ab') as stream:
            stream.write(b'tampered')
        self.run_installer('install', success=False)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_tampered_digest_rejected(self):
        lines = self.manifest_lines()
        digest, name = lines[0].split('  ', 1)
        changed = ('0' if digest[0] != '0' else '1') + digest[1:]
        self.write_manifest([changed + '  ' + name] + lines[1:])
        self.run_installer('install', success=False)
        self.assert_no_registration()
        self.assertFalse(self.base.exists())

    def test_dangling_registration_symlink_rejected(self):
        self.entry.parent.mkdir(parents=True)
        target = self.root / 'must-not-be-created.conf'
        self.entry.symlink_to(target)
        self.run_installer('install', success=False)
        self.assertTrue(self.entry.is_symlink())
        self.assertFalse(target.exists())
        self.assertFalse(self.addon.exists())
        self.assertFalse(self.base.exists())

    def test_target_library_symlink_rejected(self):
        self.base.mkdir(parents=True)
        target = self.root / 'external-library'
        target.write_bytes((self.bundle / 'libai-chewing.so').read_bytes())
        (self.base / 'libai-chewing.so').symlink_to(target)
        self.run_installer('install', success=False)
        self.assertTrue((self.base / 'libai-chewing.so').is_symlink())
        self.assertEqual(target.read_bytes(), (self.bundle / 'libai-chewing.so').read_bytes())
        self.assert_no_registration()

    def test_dangling_target_library_symlink_rejected(self):
        self.base.mkdir(parents=True)
        target = self.root / 'must-not-be-created.so'
        (self.base / 'libai-chewing.so').symlink_to(target)
        self.run_installer('install', success=False)
        self.assertTrue((self.base / 'libai-chewing.so').is_symlink())
        self.assertFalse(target.exists())
        self.assert_no_registration()

    def test_version_directory_symlink_rejected(self):
        self.base.parent.mkdir(parents=True)
        target = self.root / 'external-version'
        target.mkdir()
        (target / 'libai-chewing.so').write_bytes((self.bundle / 'libai-chewing.so').read_bytes())
        self.base.symlink_to(target, target_is_directory=True)
        self.run_installer('install', success=False)
        self.assertTrue(self.base.is_symlink())
        self.assert_no_registration()

    def test_remove_preflights_both_registrations(self):
        self.run_installer('install')
        saved_addon = self.addon.read_bytes()
        self.entry.write_text('unmanaged second registration\n')
        self.run_installer('remove', success=False)
        self.assertEqual(self.addon.read_bytes(), saved_addon)
        self.assertEqual(self.entry.read_text(), 'unmanaged second registration\n')


    def run_desktop_installer(self, mode='install', shell='50.1', existing=False, incompatible=False, fail=False, skip=False):
        import contextlib, importlib.util, io, json, runpy, zipfile
        from types import SimpleNamespace
        from unittest.mock import patch
        sys.dont_write_bytecode = True
        spec=importlib.util.spec_from_file_location('panel_setup',self.bundle/'resources/panel_setup.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        destination=self.data/'gnome-shell/extensions/kimpanel@kde.org'
        if existing:
            destination.mkdir(parents=True,exist_ok=True)
            (destination/'metadata.json').write_text(json.dumps({'uuid':module.UUID,'version':92,'shell-version':['51' if incompatible else shell.split('.')[0]]}))
            (destination/'preserve.txt').write_text('existing extension')
        names=['keep@other']
        calls=[]
        class Desktop:
            def version(self):return shell
            def permitted(self):return True
            def info(self):return {}
            def enable(self):
                if module.UUID not in names:names.append(module.UUID)
        def runner(args,**kwargs):
            calls.append(args)
            if fail:return SimpleNamespace(returncode=1,stderr='synthetic failure')
            self.assertNotIn('--force',args)
            destination.mkdir(parents=True)
            with zipfile.ZipFile(args[-1]) as z:z.extractall(destination)
            return SimpleNamespace(returncode=0,stderr='',stdout=module.UUID)
        original_apply=module.apply
        output=io.StringIO()
        env=dict(self.env,XDG_CURRENT_DESKTOP='ubuntu:GNOME')
        # Native GI types must not be unloaded by patch.dict(sys.modules).
        # Import once in a synthetic environment before snapshotting modules.
        with patch.dict(os.environ,env):
            import gi
            gi.require_version('Gtk','3.0')
            from gi.repository import Gtk
        argv=[str(self.bundle/'install-preview.py'),mode]+(['--skip-desktop-panel'] if skip else [])
        code=0
        with patch.dict(os.environ,env),patch.dict(sys.modules,{'panel_setup':module}), \
             patch.object(module,'GnomeDesktop',return_value=Desktop()), \
             patch.object(module.shutil,'which',return_value='/usr/bin/gnome-extensions'), \
             patch.object(module,'apply',side_effect=lambda plan:original_apply(plan,runner)), \
             patch.object(sys,'argv',argv),patch.object(sys,'path',sys.path[:]),contextlib.redirect_stdout(output):
            try:runpy.run_path(str(self.bundle/'install-preview.py'),run_name='__main__')
            except SystemExit as error:code=error.code
        self.assertEqual(self.dictionary.read_bytes(),SENTINEL)
        self.assertEqual(self.native_dictionary.read_bytes(),SENTINEL)
        return code,output.getvalue(),destination,names,calls

    def test_gnome50_install_includes_panel(self):
        code,out,dest,names,calls=self.run_desktop_installer()
        self.assertEqual(code,0)
        self.assertTrue(self.addon.exists())
        self.assertTrue((dest/'extension.js').exists())
        self.assertIn('登出 Ubuntu 再登入',out)
        self.assertEqual(names,['keep@other','kimpanel@kde.org'])
        self.assertIn('kimpanel-92.zip',calls[0][-1])

    def test_gnome46_selects_compatible_panel(self):
        code,out,dest,names,calls=self.run_desktop_installer(shell='46.0')
        self.assertEqual(code,0)
        self.assertIn('kimpanel-83.zip',calls[0][-1])

    def test_gnome_check_never_installs_panel(self):
        code,out,dest,names,calls=self.run_desktop_installer('check')
        self.assertEqual(code,0)
        self.assertFalse(dest.exists())
        self.assertEqual(names,['keep@other'])
        self.assertFalse(calls)
        self.assert_no_registration()

    def test_existing_panel_preserved_by_install_and_remove(self):
        code,out,dest,names,calls=self.run_desktop_installer(existing=True)
        self.assertEqual(code,0)
        self.assertFalse(calls)
        self.run_installer('remove')
        self.assertEqual((dest/'preserve.txt').read_text(),'existing extension')

    def test_incompatible_panel_refused_before_ime_registration(self):
        code,out,dest,names,calls=self.run_desktop_installer(existing=True,incompatible=True)
        self.assertNotEqual(code,0)
        self.assertFalse(self.base.exists())
        self.assert_no_registration()
        self.assertEqual((dest/'preserve.txt').read_text(),'existing extension')

    def test_panel_mode_preserves_existing_ime_registration(self):
        self.addon.parent.mkdir(parents=True)
        self.addon.write_bytes(b'previous IME registration')
        code,out,dest,names,calls=self.run_desktop_installer('panel')
        self.assertEqual(code,0)
        self.assertEqual(self.addon.read_bytes(),b'previous IME registration')
        self.assertFalse(self.base.exists())

    def test_explicit_skip_panel(self):
        code,out,dest,names,calls=self.run_desktop_installer(skip=True)
        self.assertEqual(code,0)
        self.assertFalse(dest.exists())
        self.assertFalse(calls)
        self.assertEqual(names,['keep@other'])
        self.assertTrue(self.addon.exists())

    def test_panel_failure_retry_retains_dictionary(self):
        code,out,dest,names,calls=self.run_desktop_installer(fail=True)
        self.assertNotEqual(code,0)
        self.assert_no_registration()
        code,out,dest,names,calls=self.run_desktop_installer()
        self.assertEqual(code,0)
        self.assertTrue(self.addon.exists())

if __name__ == '__main__':
    unittest.main(verbosity=2)
