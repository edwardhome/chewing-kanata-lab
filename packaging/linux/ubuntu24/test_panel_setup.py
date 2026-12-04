#!/usr/bin/env python3
"""Only synthetic desktops and temporary directories; no live GNOME writes."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent/'resources'))
import panel_setup as panel

class Desktop:
    def __init__(self, root, version="50.1"):
        self.root=root
        self.shell=version
        self.allowed=True
        self.known=False
        self.active=False
        self.names=['existing@other']
        self.calls=0
    def version(self): return self.shell
    def permitted(self): return self.allowed
    def info(self):
        return {'path':str(self.root),'state':1 if self.active else 2} if self.known else {}
    def enabled(self): return self.names[:]
    def enable(self):
        self.calls+=1
        if panel.UUID not in self.names:self.names.append(panel.UUID)
        if self.known:self.active=True

class PanelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.resources=self.root/'resources'
        shutil.copytree(Path(__file__).parent/'kimpanel',self.resources/'kimpanel')
        self.data=self.root/'data'
        self.destination=self.data/'gnome-shell/extensions'/panel.UUID
        self.desktop=Desktop(self.destination)
        self.env={'XDG_DATA_HOME':str(self.data),'XDG_CURRENT_DESKTOP':'ubuntu:GNOME'}
        patcher=patch.object(panel.shutil,'which',return_value='/usr/bin/gnome-extensions')
        patcher.start();self.addCleanup(patcher.stop)
        self.commands=[]
    def prepare(self):return panel.prepare(self.resources,desktop=self.desktop,environ=self.env)
    def runner(self,args,**kwargs):
        self.commands.append(args)
        self.assertNotIn('--force',args)
        self.destination.mkdir(parents=True)
        with zipfile.ZipFile(args[-1]) as archive:archive.extractall(self.destination)
        return SimpleNamespace(returncode=0,stdout=panel.UUID,stderr='')
    def existing(self,version=92,shell='50'):
        self.destination.mkdir(parents=True)
        (self.destination/'metadata.json').write_text(json.dumps({'uuid':panel.UUID,'version':version,'shell-version':[shell]}))
        (self.destination/'user-marker').write_text('preserved')
    def test_50_new_install_login_required(self):
        plan=self.prepare()
        self.assertEqual(plan['version'],92)
        result=panel.apply(plan,self.runner)
        self.assertEqual(result['status'],'login-required')
        self.assertEqual(self.desktop.names,['existing@other',panel.UUID])
        self.assertTrue((self.destination/'extension.js').is_file())
    def test_46_selects_83(self):
        self.desktop.shell='46.0'
        self.assertEqual(self.prepare()['version'],83)
    def test_unsupported_keeps_desktop(self):
        self.desktop.shell='51'
        plan=self.prepare()
        self.assertEqual(panel.apply(plan,self.runner)['status'],'unsupported')
        self.assertFalse(self.commands)
    def test_non_gnome_does_not_connect(self):
        with patch.object(panel,'GnomeDesktop',side_effect=AssertionError('no connection')):
            plan=panel.prepare(self.resources,environ={'XDG_CURRENT_DESKTOP':'KDE'})
        self.assertEqual(plan['status'],'not-required')
    def test_global_extensions_disabled_preserved(self):
        self.desktop.allowed=False
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse(self.destination.exists())
    def test_existing_compatible_preserved(self):
        self.existing()
        before=(self.destination/'metadata.json').read_bytes()
        plan=self.prepare()
        panel.apply(plan,self.runner)
        self.assertEqual((self.destination/'metadata.json').read_bytes(),before)
        self.assertEqual((self.destination/'user-marker').read_text(),'preserved')
        self.assertFalse(self.commands)
    def test_existing_older_compatible_preserved(self):
        self.existing(version=91)
        self.assertEqual(self.prepare()['version'],91)
    def test_existing_incompatible_rejected(self):
        self.existing(shell='51')
        with self.assertRaises(ValueError):self.prepare()
        self.assertEqual((self.destination/'user-marker').read_text(),'preserved')
    def test_corrupt_archive_rejected(self):
        (self.resources/'kimpanel/kimpanel-92.zip').write_bytes(b'bad')
        with self.assertRaises(ValueError):self.prepare()
    def test_bad_manifest_version_rejected(self):
        p=self.resources/'kimpanel/manifest.json';value=json.loads(p.read_text())
        value['releases'][1]['version']=93;p.write_text(json.dumps(value))
        with self.assertRaises(ValueError):self.prepare()
    def test_archive_traversal_rejected(self):
        p=self.root/'bad.zip'
        with zipfile.ZipFile(p,'w') as archive:
            archive.writestr('../outside','bad')
            archive.writestr('metadata.json',json.dumps({'uuid':panel.UUID}))
        with self.assertRaises(ValueError):panel.archive_metadata(p,hashlib.sha256(p.read_bytes()).hexdigest())
    def test_path_symlink_preserved(self):
        target=self.root/'target';target.mkdir()
        self.destination.parent.mkdir(parents=True)
        self.destination.symlink_to(target)
        with self.assertRaises(ValueError):self.prepare()
        self.assertTrue(self.destination.is_symlink())
    def test_metadata_symlink_preserved(self):
        self.existing()
        p=self.destination/'metadata.json';raw=p.read_bytes();p.unlink()
        target=self.root/'metadata.json';target.write_bytes(raw);p.symlink_to(target)
        with self.assertRaises(ValueError):self.prepare()
    def test_new_path_race_refused(self):
        plan=self.prepare();self.destination.mkdir(parents=True)
        with self.assertRaises(ValueError):panel.apply(plan,self.runner)
        self.assertFalse(self.commands)
    def test_permission_changed_after_preflight(self):
        plan=self.prepare();self.desktop.allowed=False
        with self.assertRaises(ValueError):panel.apply(plan,self.runner)
        self.assertFalse(self.commands)
    def test_install_failure_does_not_enable(self):
        plan=self.prepare()
        with self.assertRaises(ValueError):
            panel.apply(plan,lambda *a,**kw:SimpleNamespace(returncode=1,stderr='synthetic failure'))
        self.assertEqual(self.desktop.calls,0)
    def test_activation_failure_can_retry_existing_files(self):
        plan=self.prepare()
        original=self.desktop.enable
        self.desktop.enable=lambda:(_ for _ in ()).throw(ValueError('synthetic settings failure'))
        with self.assertRaises(ValueError):panel.apply(plan,self.runner)
        self.assertTrue(self.destination.exists())
        self.desktop.enable=original
        panel.apply(self.prepare(),self.runner)
        self.assertEqual(len(self.commands),1)
    def test_active_existing_is_reported(self):
        self.existing();self.desktop.known=True
        result=panel.apply(self.prepare(),self.runner)
        self.assertEqual(result['status'],'active')
    def test_repeat_is_idempotent(self):
        panel.apply(self.prepare(),self.runner)
        panel.apply(self.prepare(),self.runner)
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.desktop.names.count(panel.UUID),1)
    def test_relative_data_path_rejected(self):
        self.env['XDG_DATA_HOME']='relative'
        with self.assertRaises(ValueError):self.prepare()
    def test_missing_installer_is_preflight_failure(self):
        with patch.object(panel.shutil,'which',return_value=None):
            with self.assertRaises(ValueError):self.prepare()
    def test_check_plan_never_writes(self):
        self.prepare()
        self.assertFalse(self.data.exists())
        self.assertEqual(self.desktop.calls,0)


    def test_runtime_error_is_not_reported_as_pending_login(self):
        self.existing();self.desktop.known=True
        plan=self.prepare()
        self.desktop.info=lambda:{'path':str(self.destination),'state':3,'error':'synthetic runtime error'}
        with self.assertRaisesRegex(ValueError,'synthetic runtime error'):
            panel.apply(plan,self.runner)

    def test_specific_extension_policy_is_preserved(self):
        self.existing()
        self.desktop.info=lambda:{'path':str(self.destination),'state':2,'canChange':False}
        with self.assertRaises(ValueError):self.prepare()
        self.assertEqual(self.desktop.calls,0)

if __name__=='__main__':unittest.main(verbosity=2)
