#!/usr/bin/env python3
"""Install the bundled GNOME panel without changing unrelated extensions."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import zipfile

UUID = "kimpanel@kde.org"

def unpack(value):
    if hasattr(value, "unpack"):
        return unpack(value.unpack())
    if isinstance(value, dict):
        return {key: unpack(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [unpack(item) for item in value]
    return value

class GnomeDesktop:
    def __init__(self):
        from gi.repository import Gio, GLib
        self.Gio = Gio
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        owned = connection.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
            "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", ("org.gnome.Shell",)),
            GLib.VariantType.new("(b)"), Gio.DBusCallFlags.NONE, 5000, None)
        if not unpack(owned)[0]:
            raise ValueError("目前連線不是已登入的 GNOME 桌面。")
        self.proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE,
            None, "org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions",
            "org.gnome.Shell.Extensions", None)
        if not self.proxy.get_name_owner():
            raise ValueError("請在已登入的 GNOME 桌面終端機執行安裝。")
        self.settings = Gio.Settings.new("org.gnome.shell")

    def version(self):
        return unpack(self.proxy.get_cached_property("ShellVersion"))

    def permitted(self):
        return bool(unpack(self.proxy.get_cached_property("UserExtensionsEnabled"))) and self.settings.is_writable("enabled-extensions")

    def info(self):
        from gi.repository import GLib
        value = self.proxy.call_sync("GetExtensionInfo", GLib.Variant("(s)", (UUID,)),
                                    self.Gio.DBusCallFlags.NONE, 5000, None)
        return unpack(value)[0]

    def enabled(self):
        return list(self.settings.get_strv("enabled-extensions"))

    def enable(self):
        current = self.enabled()
        if UUID not in current:
            if not self.settings.set_strv("enabled-extensions", current + [UUID]):
                raise ValueError("無法儲存 Kimpanel 啟用設定。")
            self.Gio.Settings.sync()
        if UUID not in self.enabled():
            raise ValueError("Kimpanel 啟用設定尚未保存。")
        # A newly installed extension is often discovered only at the next login.
        # Do not restart GNOME Shell or Fcitx to force discovery.
        if self.info():
            from gi.repository import GLib
            self.proxy.call_sync("EnableExtension", GLib.Variant("(s)", (UUID,)),
                                 self.Gio.DBusCallFlags.NONE, 5000, None)

def archive_metadata(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Kimpanel 套件不存在或是符號連結。")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Kimpanel 套件校驗失敗。")
    with zipfile.ZipFile(path) as bundle:
        names = set()
        total = 0
        for item in bundle.infolist():
            name = PurePosixPath(item.filename)
            total += item.file_size
            if (name.is_absolute() or ".." in name.parts or "\\" in item.filename
                    or item.filename in names or stat.S_ISLNK(item.external_attr >> 16)
                    or total > 8 * 1024 * 1024):
                raise ValueError("Kimpanel 套件路徑或大小不合法。")
            names.add(item.filename)
        metadata = json.loads(bundle.read("metadata.json"))
    if metadata.get("uuid") != UUID:
        raise ValueError("Kimpanel 套件識別碼不符。")
    return metadata

def is_gnome(environ):
    names = (environ.get("XDG_CURRENT_DESKTOP", "") + ":" +
             environ.get("XDG_SESSION_DESKTOP", "")).lower().split(":")
    return any(name in ("gnome", "ubuntu", "ubuntu-wayland", "ubuntu-xorg") for name in names)

def prepare(resources, desktop=None, environ=None, force=False):
    """Read-only preflight. The caller may apply only after all IME checks pass."""
    env = os.environ if environ is None else environ
    if desktop is None and not force and not is_gnome(env):
        return {"status": "not-required", "message": "目前未辨識為 GNOME 桌面，保留原候選面板。"}
    try:
        desktop = desktop or GnomeDesktop()
    except Exception as error:
        raise ValueError("無法檢查 GNOME 面板；請在桌面終端機安裝，或明確使用 --skip-desktop-panel。\n" + str(error)) from error
    version = desktop.version()
    match = re.match(r"^([0-9]+)(?:\.|$)", str(version))
    if not match:
        raise ValueError("無法辨識 GNOME Shell 版本。")
    major = int(match.group(1))
    vendor = Path(resources) / "kimpanel"
    manifest = json.loads((vendor / "manifest.json").read_text())
    if manifest.get("uuid") != UUID:
        raise ValueError("Kimpanel 清單識別碼不符。")
    selected = next((row for row in manifest["releases"] if row["shell_major"] == major), None)
    if selected is None:
        return {"status": "unsupported", "message": f"GNOME {major} 不在本包自動設定範圍（46、50），保留既有面板；請另行設定相容 Kimpanel。"}
    if not desktop.permitted():
        raise ValueError("GNOME 已停用使用者擴充套件或鎖定設定，未擅自解除限制。請自行啟用，或使用 --skip-desktop-panel。")
    filename = selected["archive"]
    if Path(filename).name != filename or not filename.endswith(".zip"):
        raise ValueError("Kimpanel 清單檔名不合法。")
    archive = vendor / filename
    metadata = archive_metadata(archive, selected["sha256"])
    if metadata.get("version") != selected["version"] or str(major) not in metadata.get("shell-version", []):
        raise ValueError("隨附 Kimpanel 與目前 GNOME 不相容。")
    root = Path(env.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    if not root.is_absolute():
        raise ValueError("XDG_DATA_HOME 必須是絕對路徑。")
    known = desktop.info()
    if known.get("canChange") is False and known.get("state") != 1:
        raise ValueError("既有 Kimpanel 受桌面政策限制，未擅自變更。")
    destination = Path(known["path"]) if known.get("path") else root / "gnome-shell/extensions" / UUID
    existing = destination.exists() or destination.is_symlink()
    if existing:
        meta_path = destination / "metadata.json"
        if destination.is_symlink() or not destination.is_dir() or meta_path.is_symlink():
            raise ValueError("既有 Kimpanel 路徑不是一般目錄，已保留，請自行檢查。")
        previous = json.loads(meta_path.read_text())
        if previous.get("uuid") != UUID or str(major) not in previous.get("shell-version", []):
            raise ValueError("既有 Kimpanel 不支援目前 GNOME，已保留而未覆寫。請先自行更新相容版本。")
    else:
        previous = None
        if shutil.which("gnome-extensions") is None:
            raise ValueError("找不到 gnome-extensions，請先安裝 gnome-shell 套件。")
    return {"status": "ready", "desktop": desktop, "archive": archive,
            "destination": destination, "existing": existing,
            "version": previous.get("version", "unknown") if previous else selected["version"],
            "message": ("保留既有相容 Kimpanel 並啟用。" if existing else
                        f"將離線安裝 Kimpanel {selected['version']} 並啟用；可能需要登出再登入。")}

def apply(plan, runner=subprocess.run):
    if plan["status"] != "ready":
        return {"status": plan["status"], "message": plan["message"]}
    desktop = plan["desktop"]
    if not desktop.permitted():
        raise ValueError("GNOME 擴充套件權限已變更，未修改面板。")
    if not plan["existing"]:
        if plan["destination"].exists() or plan["destination"].is_symlink():
            raise ValueError("Kimpanel 路徑已由其他程序建立，請重新執行以核對。")
        result = runner(["gnome-extensions", "install", "--print-uuid", str(plan["archive"])],
                        capture_output=True, text=True)
        if result.returncode:
            raise ValueError("Kimpanel 安裝未完成，請檢查後重試：" + result.stderr.strip())
    try:
        desktop.enable()
    except Exception as error:
        raise ValueError("Kimpanel 檔案已保留，但啟用未完成；重新執行 panel 模式可接續，不必移除私人資料。\n" + str(error)) from error
    info = desktop.info()
    if info.get("error") or info.get("state") in (3, 4):
        raise ValueError("Kimpanel 啟動失敗，請檢查 GNOME 擴充套件錯誤：" + str(info.get("error") or info.get("state")))
    active = info.get("state") == 1
    return {"status": "active" if active else "login-required",
            "version": plan["version"],
            "message": ("Kimpanel 已啟用並正在作用。請在原本的程式測試選字框。" if active else
                        "Kimpanel 已安裝，啟用設定已保存。請先儲存工作，登出 Ubuntu 再登入，讓新面板生效。")}
