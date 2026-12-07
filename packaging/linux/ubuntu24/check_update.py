#!/usr/bin/env python3
"""Explicit read-only stable Ubuntu release check; never downloads or installs."""
import json
import re
import urllib.error
import urllib.request

CURRENT_VERSION = "1.5.2-dev.ubuntu.1"
RELEASES_API = "https://api.github.com/repos/edwardhome/chewing-kanata-lab/releases?per_page=100"
RELEASE_PREFIX = "https://github.com/edwardhome/chewing-kanata-lab/releases/"


def version_tuple(tag):
    match = re.fullmatch(r"(?:ubuntu-v|v)(\d+)\.(\d+)\.(\d+)", tag)
    return tuple(map(int, match.groups())) if match else None


def select_release(releases):
    if not isinstance(releases, list):
        raise ValueError("Invalid release response")
    current = version_tuple("v" + CURRENT_VERSION.split("-", 1)[0])
    if current is None:
        raise ValueError("Invalid current version")
    candidates = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name", ""))
        version = version_tuple(tag)
        if not tag.startswith("ubuntu-v") or version is None:
            continue
        url = str(release.get("html_url", ""))
        if not url.startswith(RELEASE_PREFIX + "tag/"):
            continue
        asset_url = None
        for asset in release.get("assets", []):
            name = str(asset.get("name", ""))
            download = str(asset.get("browser_download_url", ""))
            if (name.startswith("AI-Chewing-Ubuntu") and "amd64" in name
                    and name.endswith(".tar.gz")
                    and download.startswith(RELEASE_PREFIX + "download/")):
                asset_url = download
                break
        candidates.append((version, {"tag": tag, "version": ".".join(map(str, version)),
            "name": release.get("name", tag), "url": url, "asset_url": asset_url,
            "prerelease": False, "update_available": (version > current or (version == current and "-" in CURRENT_VERSION))}))
    return max(candidates, key=lambda row: row[0])[1] if candidates else None


def check_latest_ubuntu_release(api_url=RELEASES_API, timeout=5.0):
    req = urllib.request.Request(api_url, headers={
        "Accept": "application/vnd.github+json", "User-Agent": f"ai-chewing-ubuntu/{CURRENT_VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError("Release service returned an error")
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Release response exceeds size limit")
    return select_release(json.loads(raw))


def main():
    print(f"Current version: {CURRENT_VERSION}")
    try:
        latest = check_latest_ubuntu_release()
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f"Update check unavailable: {error}")
        return 1
    if not latest:
        print("No stable Ubuntu release found.")
    else:
        print(("Update available: " if latest["update_available"] else "No newer stable version: ") + latest["tag"])
        print(latest["asset_url"] or latest["url"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
