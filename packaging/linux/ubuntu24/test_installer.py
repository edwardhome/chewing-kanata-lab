"""Exercise the installer only in copied bundles and disposable HOME directories."""
from pathlib import Path
import os
import hashlib
import json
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
            'panel_setup.py', 'installer_state.py', 'kimpanel/manifest.json', 'kimpanel/kimpanel-83.zip',
            'kimpanel/kimpanel-92.zip', 'kimpanel/source-83.tar.gz', 'kimpanel/source-92.tar.gz',
            'kimpanel/COPYING', 'kimpanel/NOTICE.txt',
            'settings_store.py', 'f-layer-defaults.json', 'app_rules.py',
            'app-rules.default.json', 'runtime_capabilities.py', 'managed_lexicon_ui.py',
            'ai_chewing_lexicon.py', 'keybindings.py', 'keybindings_ui.py',
            'engineering_exchange.py', 'desktop_actions.py', 'SHORTCUTS.txt', 'XKEYBOARD-CONFIG-COPYRIGHT.txt',
            'letter_variants.py', 'letter_variants_ui.py', 'letter-variants.default.json', 'LETTER_VARIANTS.txt',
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

    def test_identical_install_is_idempotent(self):
        self.run_installer('install')
        saved = {p: p.read_bytes() for p in (self.addon, self.entry, self.launcher)}
        backups = sorted((self.data / 'ai-chewing/registration-backups').iterdir())
        result = self.run_installer('install')
        self.assertIn('已安裝且完整', result.stdout)
        self.assertEqual(sorted((self.data / 'ai-chewing/registration-backups').iterdir()), backups)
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


    def write_bundle_manifest(self, bundle):
        files = sorted(p for p in bundle.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
        (bundle / 'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest() +
            '  ' + p.relative_to(bundle).as_posix() + '\n' for p in files))

    def install_previous(self, version='1.5.0'):
        environment_key = {'1.5.0': 'AI_CHEWING_TEST_PREVIOUS_BUNDLE',
                           '1.5.1': 'AI_CHEWING_TEST_PREVIOUS_151_BUNDLE',
                           '1.5.2-dev.ubuntu.1': 'AI_CHEWING_TEST_PREVIOUS_152_BUNDLE',
                           '1.6.0-dev.ubuntu.1': 'AI_CHEWING_TEST_PREVIOUS_160_DEV_BUNDLE',
                           '1.4.0-dev.ubuntu.3': 'AI_CHEWING_TEST_PREVIOUS_DEV3_BUNDLE',
                           '1.4.0-dev.ubuntu.4': 'AI_CHEWING_TEST_PREVIOUS_DEV4_BUNDLE'}.get(version)
        supplied = os.environ.get(environment_key) if environment_key else None
        if supplied:
            previous_bundle = Path(supplied)
        else:
            previous_bundle = self.root / ('previous-' + version)
            shutil.copytree(self.bundle, previous_bundle)
            installer = previous_bundle / 'install-preview.py'
            installer.write_text(installer.read_text().replace("VERSION = '" + VERSION + "'",
                                                               "VERSION = '" + version + "'", 1))
            self.write_bundle_manifest(previous_bundle)
        result = subprocess.run([sys.executable, str(previous_bundle / 'install-preview.py'), 'install'],
                                env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return self.data / 'ai-chewing/previews' / version

    def registration_snapshot(self):
        return {path: path.read_bytes() if path.exists() else None for path in (self.addon, self.entry, self.launcher)}

    def test_previous_release_upgrades_with_exact_backup_and_preserved_data(self):
        old_base = self.install_previous()
        previous = self.registration_snapshot()
        old_payload = {str(p.relative_to(old_base)): p.read_bytes() for p in old_base.rglob('*') if p.is_file()}
        setting = self.config / 'fcitx5/conf/ai-chewing.conf'
        setting.parent.mkdir(parents=True)
        setting.write_bytes(b'Layout="ETen Keyboard"\nEnableAppInputRules=True\n')
        custom = self.config / 'ai-chewing/app-rules.json'
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b'{"version":1,"rules":[]}\n')
        self.run_installer('install')
        self.assertIn(str(self.base / 'libai-chewing'), self.addon.read_text())
        self.assertEqual({str(p.relative_to(old_base)): p.read_bytes() for p in old_base.rglob('*') if p.is_file()}, old_payload)
        self.assertEqual(setting.read_bytes(), b'Layout="ETen Keyboard"\nEnableAppInputRules=True\n')
        self.assertEqual(custom.read_bytes(), b'{"version":1,"rules":[]}\n')
        backups = [p for p in (self.data / 'ai-chewing/registration-backups').iterdir()
                   if (p / 'transaction.json').is_file() and json.loads((p / 'transaction.json').read_text())['previous_version'] == '1.5.0']
        self.assertEqual(len(backups), 1)
        for name, path in zip(('addon.conf', 'inputmethod.conf', 'settings.desktop'), previous):
            self.assertEqual((backups[0] / name).read_bytes(), previous[path])
        self.assertEqual(json.loads((backups[0] / 'transaction.json').read_text())['status'], 'complete')

    def test_check_previous_release_reports_upgrade_without_changes(self):
        self.install_previous()
        before = self.home_snapshot()
        result = self.run_installer('check')
        self.assertIn('可直接升級', result.stdout)
        self.assertIn('目前註冊版本：1.5.0', result.stdout)
        self.assertIn('（此檢查未執行）', result.stdout)
        self.assertEqual(self.home_snapshot(), before)

    def test_modified_managed_registration_is_preserved(self):
        self.install_previous()
        self.launcher.write_text(self.launcher.read_text() + 'X-UserSetting=true\n')
        before = self.registration_snapshot()
        result = self.run_installer('install', success=False)
        self.assertIn('自訂修改', result.stderr)
        self.assertEqual(self.registration_snapshot(), before)
        self.assertFalse(self.base.exists())

    def test_missing_previous_payload_is_preserved(self):
        old_base = self.install_previous()
        (old_base / 'libai-chewing.so').unlink()
        before = self.registration_snapshot()
        self.run_installer('install', success=False)
        self.assertEqual(self.registration_snapshot(), before)
        self.assertFalse(self.base.exists())

    def test_modified_previous_payload_is_preserved(self):
        old_base = self.install_previous()
        (old_base / 'resources/engineering-terms.json').write_text('modified')
        before = self.registration_snapshot()
        self.run_installer('install', success=False)
        self.assertEqual(self.registration_snapshot(), before)
        self.assertFalse(self.base.exists())

    def test_mixed_registration_versions_are_preserved(self):
        self.install_previous()
        self.entry.write_text(self.entry.read_text().replace('preview 1.5.0', 'preview 1.4.0', 1))
        before = self.registration_snapshot()
        result = self.run_installer('install', success=False)
        self.assertIn('版本混合', result.stderr)
        self.assertEqual(self.registration_snapshot(), before)

    def test_newer_version_is_not_downgraded(self):
        major, minor, patch = map(int, re.match(r'(\d+)\.(\d+)\.(\d+)', VERSION).groups())
        self.install_previous(f'{major}.{minor}.{patch + 1}')
        before = self.registration_snapshot()
        result = self.run_installer('install', success=False)
        self.assertIn('既有版本較新', result.stderr)
        self.assertEqual(self.registration_snapshot(), before)
        self.assertFalse(self.base.exists())

    def test_same_version_changed_payload_is_preserved(self):
        self.run_installer('install')
        before = self.registration_snapshot()
        (self.bundle / 'README.txt').write_text('different package same version')
        self.write_bundle_manifest(self.bundle)
        result = self.run_installer('install', success=False)
        self.assertIn('Existing different package preserved', result.stderr)
        self.assertEqual(self.registration_snapshot(), before)

    def test_partial_known_registration_can_be_completed(self):
        self.install_previous()
        self.launcher.unlink()
        self.run_installer('install')
        self.assertTrue(self.launcher.is_file())
        self.assertIn(VERSION, self.launcher.read_text())

    def test_symlinked_registration_parent_is_preserved(self):
        external = self.root / 'external-applications'
        external.mkdir()
        (self.data / 'applications').symlink_to(external, target_is_directory=True)
        self.run_installer('install', success=False)
        self.assertFalse(self.addon.exists())
        self.assertFalse(list(external.iterdir()))

    def test_panel_failure_during_upgrade_keeps_old_registration(self):
        self.install_previous()
        before = self.registration_snapshot()
        code, out, destination, names, calls = self.run_desktop_installer(fail=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.registration_snapshot(), before)
        code, out, destination, names, calls = self.run_desktop_installer()
        self.assertEqual(code, 0, out)
        self.assertIn(VERSION, self.addon.read_text())

    def test_upgrade_write_failure_rolls_back_previous_registration(self):
        from unittest.mock import patch
        import importlib.util
        spec = importlib.util.spec_from_file_location('installer_state', self.bundle / 'resources/installer_state.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.install_previous()
        before = self.registration_snapshot()
        original = module.os.replace
        failed = False
        def replace(source, target):
            nonlocal failed
            if Path(target) == self.entry and not failed:
                failed = True
                raise OSError('synthetic registration write failure')
            return original(source, target)
        with patch.dict(sys.modules, {'installer_state': module}), patch.object(module.os, 'replace', side_effect=replace):
            code, out, destination, names, calls = self.run_desktop_installer(skip=True)
        self.assertNotEqual(code, 0)
        self.assertTrue(failed)
        self.assertEqual(self.registration_snapshot(), before)
        receipts = list((self.data / 'ai-chewing/registration-backups').glob('*/transaction.json'))
        self.assertTrue(any(json.loads(p.read_text())['status'] == 'rolled-back' for p in receipts))
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())

    def test_legacy_development_release_4_upgrades(self):
        self.install_previous('1.4.0-dev.ubuntu.4')
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())

    def test_previous_panel_release_151_upgrades(self):
        self.install_previous('1.5.1')
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())

    def test_accepted_152_preview_preserves_letter_settings_during_upgrade(self):
        self.install_previous('1.5.2-dev.ubuntu.1')
        path = self.config / 'ai-chewing/letter-variants.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        contents = b'preserved synthetic user letter configuration'
        path.write_bytes(contents)
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())
        self.assertEqual(path.read_bytes(), contents)
        backups = self.data / 'ai-chewing/registration-backups'
        self.assertTrue(any(json.loads(p.read_text())['previous_version'] == '1.5.2-dev.ubuntu.1'
                            for p in backups.glob('*/transaction.json')))

    def test_160_candidate_upgrades_with_ordered_letter_table_preserved(self):
        self.install_previous('1.6.0-dev.ubuntu.1')
        path = self.config / 'ai-chewing/letter-variants.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        document = json.loads((self.bundle / 'resources/letter-variants.default.json').read_text())
        document['letters']['a'] = ['α', 'Å', 'a']
        contents = (json.dumps(document, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        path.write_bytes(contents)
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())
        self.assertEqual(path.read_bytes(), contents)
        backups = self.data / 'ai-chewing/registration-backups'
        self.assertTrue(any(json.loads(p.read_text())['previous_version'] == '1.6.0-dev.ubuntu.1'
                            for p in backups.glob('*/transaction.json')))

    def test_legacy_development_release_3_upgrades(self):
        self.install_previous('1.4.0-dev.ubuntu.3')
        self.run_installer('install')
        self.assertIn(VERSION, self.addon.read_text())

    def test_same_numeric_stable_release_is_not_downgraded_to_preview(self):
        if '-dev.' not in VERSION:
            self.skipTest('Only meaningful for development packages')
        self.install_previous(VERSION.split('-')[0])
        before = self.registration_snapshot()
        result = self.run_installer('install', success=False)
        self.assertIn('既有版本較新', result.stderr)
        self.assertEqual(self.registration_snapshot(), before)

    def test_package_copy_failure_leaves_no_partial_version(self):
        from unittest.mock import patch
        import importlib.util
        spec = importlib.util.spec_from_file_location('installer_state', self.bundle / 'resources/installer_state.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.install_previous()
        before = self.registration_snapshot()
        original = module.shutil.copy2
        def copy(source, target, *args, **kwargs):
            if Path(source).name == 'README.txt':
                raise OSError('synthetic package copy failure')
            return original(source, target, *args, **kwargs)
        with patch.dict(sys.modules, {'installer_state': module}), patch.object(module.shutil, 'copy2', side_effect=copy):
            code, out, destination, names, calls = self.run_desktop_installer(skip=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.registration_snapshot(), before)
        self.assertFalse(self.base.exists())
        self.assertFalse(list(self.base.parent.glob('.install-*')))
        self.run_installer('install')

    def test_rollback_preserves_a_concurrent_external_change(self):
        from unittest.mock import patch
        import importlib.util
        spec = importlib.util.spec_from_file_location('installer_state', self.bundle / 'resources/installer_state.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.install_previous()
        before = self.registration_snapshot()
        original = module.os.replace
        def replace(source, target):
            if Path(target) == self.entry:
                self.addon.write_bytes(b'concurrent external registration')
                raise OSError('synthetic concurrent change')
            return original(source, target)
        with patch.dict(sys.modules, {'installer_state': module}), patch.object(module.os, 'replace', side_effect=replace):
            code, out, destination, names, calls = self.run_desktop_installer(skip=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.addon.read_bytes(), b'concurrent external registration')
        self.assertEqual(self.entry.read_bytes(), before[self.entry])
        self.assertEqual(self.launcher.read_bytes(), before[self.launcher])
        receipts = list((self.data / 'ai-chewing/registration-backups').glob('*/transaction.json'))
        self.assertTrue(any(json.loads(p.read_text())['status'] == 'rollback-conflict' for p in receipts))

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
