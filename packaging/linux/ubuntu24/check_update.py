#!/usr/bin/env python3
"""Read-only update checker for AI Chewing Ubuntu preview releases."""
from pathlib import Path
import json
import sys
import urllib.error
import urllib.request

CURRENT_VERSION = "1.4.0-dev.ubuntu.1"
RELEASES_API = "https://api.github.com/repos/edwardhome/chewing-kanata-lab/releases?per_page=10"


def check_latest_ubuntu_release(api_url: str = RELEASES_API, timeout: float = 5.0):
    req = urllib.request.Request(
        api_url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": f"ai-chewing-ubuntu/{CURRENT_VERSION}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            return None
        data = json.loads(resp.read(256 * 1024).decode("utf-8"))
    for rel in data:
        tag = str(rel.get("tag_name", ""))
        if "ubuntu" in tag.lower():
            return {
                "tag": tag,
                "name": rel.get("name", tag),
                "url": rel.get("html_url", ""),
                "prerelease": bool(rel.get("prerelease", True)),
            }
    return None


def main() -> int:
    print(f"Current version: {CURRENT_VERSION}")
    try:
        latest = check_latest_ubuntu_release()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"Update check skipped (offline or unavailable): {exc}")
        return 1
    if not latest:
        print("No Ubuntu release found on GitHub.")
        return 0
    print(f"Latest Ubuntu release: {latest['tag']} ({latest['url']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
