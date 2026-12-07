#!/usr/bin/env python3
import unittest
from unittest.mock import patch
from check_update import select_release, RELEASE_PREFIX

def release(tag, **extra):
    result={"tag_name":tag,"html_url":RELEASE_PREFIX+"tag/"+tag,"assets":[]}
    result.update(extra)
    return result

class UpdateTests(unittest.TestCase):
    def test_numeric_order(self):
        value=select_release([release("ubuntu-v1.9.0"),release("ubuntu-v1.10.0")])
        self.assertEqual(value["version"],"1.10.0")
        self.assertTrue(value["update_available"])

    def test_equal_is_not_update(self):
        with patch("check_update.CURRENT_VERSION","1.6.0"):
            self.assertFalse(select_release([release("ubuntu-v1.6.0")])["update_available"])

    def test_old_is_not_update(self):
        self.assertFalse(select_release([release("ubuntu-v1.4.0")])["update_available"])

    def test_ignore_windows_draft_and_preview(self):
        self.assertIsNone(select_release([release("v9.0.0"),release("ubuntu-v8.0.0",draft=True),release("ubuntu-v7.0.0",prerelease=True),release("v1.4.0-dev.ubuntu.4")]))

    def test_official_asset_only(self):
        data=release("ubuntu-v1.6.0",assets=[{"name":"AI-Chewing-Ubuntu24.04-amd64-1.6.0.tar.gz","browser_download_url":"https://example.com/bad"}])
        self.assertIsNone(select_release([data])["asset_url"])
        data["assets"][0]["browser_download_url"]=RELEASE_PREFIX+"download/ubuntu-v1.6.0/file.tar.gz"
        self.assertEqual(select_release([data])["asset_url"],data["assets"][0]["browser_download_url"])

    def test_untrusted_release_rejected(self):
        self.assertIsNone(select_release([release("ubuntu-v1.6.0",html_url="https://example.com")]))

    def test_stable_replaces_same_version_candidate(self):
        with patch("check_update.CURRENT_VERSION","1.6.0-dev.ubuntu.1"):
            self.assertTrue(select_release([release("ubuntu-v1.6.0")])["update_available"])
            self.assertFalse(select_release([release("ubuntu-v1.5.1")])["update_available"])
        with patch("check_update.CURRENT_VERSION","1.6.0"):
            self.assertFalse(select_release([release("ubuntu-v1.6.0")])["update_available"])

    def test_bad_shape(self):
        with self.assertRaises(ValueError):select_release({})

if __name__=="__main__":unittest.main(verbosity=2)
