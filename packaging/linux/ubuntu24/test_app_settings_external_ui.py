#!/usr/bin/env python3
"""Exercise the actual Fcitx Qt External button on a private 1366x768 Xvfb.

The fixed click positions target Ubuntu 26.04's fcitx5-config-qt layout in C.UTF-8.
No Qt SDK is needed. All process/file state belongs to a new test directory.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent

def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--inner":
        return inner()
    if len(sys.argv) != 3:
        raise SystemExit("Usage: test_app_settings_external_ui.py BUILT_MODULE_SO NEW_PROJECT_DIRECTORY")
    module = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for relative in ("home/config/fcitx5", "home/data/fcitx5/addon", "home/data/fcitx5/inputmethod",
                     "home/data/applications", "home/cache", "tmp", "runtime"):
        (out / relative).mkdir(parents=True, exist_ok=True)
    (out / "runtime").chmod(0o700)
    stage = out / 'module with spaces and "quotes"' / "src"
    stage.mkdir(parents=True)
    shutil.copy2(module, stage / module.name)
    shutil.copytree(module.parent / "resources", stage / "resources")
    script = stage / "resources/ai_chewing_settings.py"
    original = stage / "resources/ai_chewing_settings_impl.py"
    script.rename(original)
    # This wrapper records only this fixture's executable/argv, then opens the
    # unchanged shipped GUI. It never observes another process's arguments.
    script.write_text("import json,os,runpy,sys\nfrom pathlib import Path\n"
        "Path(os.environ['APP_TEST_OUTPUT'],'launch-argv.json').write_text(json.dumps("
        "{'argv':sys.argv,'executable':sys.executable,'no_bytecode':sys.dont_write_bytecode}))\n"
        "runpy.run_path(str(Path(__file__).with_name('ai_chewing_settings_impl.py')),run_name='__main__')\n")
    env = dict(os.environ, HOME=str(out / "home"), XDG_CONFIG_HOME=str(out / "home/config"),
        XDG_DATA_HOME=str(out / "home/data"), XDG_CACHE_HOME=str(out / "home/cache"),
        XDG_RUNTIME_DIR=str(out / "runtime"), TMPDIR=str(out / "tmp"), PYTHONDONTWRITEBYTECODE="1",
        LANG="C.UTF-8", LC_ALL="C.UTF-8", GDK_BACKEND="x11", GDK_SCALE="1", GDK_DPI_SCALE="1",
        GIO_USE_VFS="local", NO_AT_BRIDGE="1", APP_TEST_EXTERNAL_ISOLATED="1",
        APP_TEST_OUTPUT=str(out), APP_TEST_MODULE=str(stage / module.name))
    subprocess.run(["/usr/bin/python3", "-B", str(HERE / "test_app_settings_dbus.py"), "--setup"], env=env, check=True)
    with (out / "external-ui.log").open("w") as log:
        subprocess.run(["dbus-run-session", "--", "xvfb-run", "-a", "-s", "-screen 0 1366x768x24",
                        "/usr/bin/python3", "-B", str(Path(__file__).resolve()), "--inner"],
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    print((out / "external-ui.log").read_text())

def inner():
    if os.environ.get("APP_TEST_EXTERNAL_ISOLATED") != "1":
        raise SystemExit("Use the outer private-session runner")
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk
    out = Path(os.environ["APP_TEST_OUTPUT"])
    module = Path(os.environ["APP_TEST_MODULE"])
    sys.path.insert(0, str(module.parent / "resources"))
    from ai_chewing_settings_impl import Fcitx
    fcitx = subprocess.Popen(["fcitx5", "--disable=all", "--enable=dbus,keyboard,ai-chewing,chttrans", "--keep"],
                             stdout=(out / "fcitx-private.log").open("w"), stderr=subprocess.STDOUT)
    config = None
    try:
        for _ in range(50):
            try:
                Fcitx().get()
                break
            except Exception:
                time.sleep(.1)
        else:
            raise RuntimeError("private Fcitx did not start")
        config = subprocess.Popen(["fcitx5-config-qt"], stdout=(out / "configtool.log").open("w"), stderr=subprocess.STDOUT)
        x11 = ctypes.CDLL("libX11.so.6")
        xtst = ctypes.CDLL("libXtst.so.6")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        display = x11.XOpenDisplay(None)
        xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
        xtst.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        x11.XFlush.argtypes = [ctypes.c_void_p]
        def click(x, y):
            xtst.XTestFakeMotionEvent(display, -1, x, y, 0)
            xtst.XTestFakeButtonEvent(display, 1, 1, 0)
            xtst.XTestFakeButtonEvent(display, 1, 0, 0)
            x11.XFlush(display)
        def screenshot(name):
            root = Gdk.get_default_root_window()
            Gdk.pixbuf_get_from_window(root, 0, 0, 1366, 768).savev(str(out / name), "png", [], [])
        time.sleep(1)
        click(100, 110)
        time.sleep(.2)
        click(400, 324)
        time.sleep(1)
        screenshot("native-config.png")
        click(499, 71)
        for _ in range(50):
            if (out / "launch-argv.json").exists():
                break
            time.sleep(.1)
        record = json.loads((out / "launch-argv.json").read_text())
        assert record == {"argv": [str(module.parent / "resources/ai_chewing_settings.py")],
                          "executable": "/usr/bin/python3", "no_bytecode": True}
        print("PASS actual QProcess launch preserves exact script argument with spaces and literal quotes", flush=True)
        time.sleep(1)
        windows = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True)
        (out / "window-metadata.txt").write_text(windows)
        assert "AI新酷音設定" in windows
        screenshot("native-launched.png")
        print("PASS native Fcitx External button opens complete GTK preferences", flush=True)
        print("PASS 2 actual Qt launch checks", flush=True)
    finally:
        if config is not None:
            config.terminate()
            config.wait(timeout=5)
        fcitx.terminate()
        fcitx.wait(timeout=5)

if __name__ == "__main__":
    main()
