#!/usr/bin/env python3
"""Explicit desktop actions: a safe recovery request and Fcitx conversion defaults."""
import copy
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

CHTTRANS_URI = "fcitx://config/addon/chttrans"

def request_input_recovery(config_root=None):
    root = Path(config_root) if config_root is not None else Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home()/".config"))) / "ai-chewing"
    if not root.is_absolute() or root.is_symlink():
        raise ValueError("恢復要求需要一般的絕對設定路徑")
    root.mkdir(parents=True, exist_ok=True)
    target = root / "input-recovery.json"
    if target.is_symlink():
        raise ValueError("保留符號連結，未寫入恢復要求")
    request = {"version": 1, "request_id": uuid.uuid4().hex, "created_at_ms": time.time_ns() // 1_000_000}
    fd, temporary = tempfile.mkstemp(prefix=".input-recovery-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(request, stream)
            stream.flush()
            os.fsync(stream.fileno())
        if target.is_symlink():
            raise ValueError("恢復通道已變動，未覆寫")
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {"request_id": request["request_id"], "expires_in_seconds": 30}

def _variant(value):
    from gi.repository import GLib
    if isinstance(value, dict):
        return GLib.Variant("a{sv}", {str(k): _variant(v) for k, v in value.items()})
    if not isinstance(value, str):
        raise ValueError("Fcitx 設定格式不符，未修改")
    return GLib.Variant("s", value)

def _get(backend):
    from gi.repository import GLib
    values, _ = backend.call("GetConfig", GLib.Variant("(s)", (CHTTRANS_URI,)))
    if not isinstance(values, dict):
        raise ValueError("無法讀取 Fcitx 簡繁轉換設定")
    enabled = values.get("EnabledIM", "")
    if enabled == "":
        names = []
    elif isinstance(enabled, dict) and all(isinstance(k, str) and k.isdigit() and isinstance(v, str) for k, v in enabled.items()):
        names = [value for _, value in sorted(enabled.items(), key=lambda item: int(item[0]))]
    else:
        raise ValueError("Fcitx 簡繁設定格式不符，未修改")
    return values, names

def get_default_simplified(backend):
    _, names = _get(backend)
    return "ai-chewing" in names

def set_default_simplified(backend, enabled, expected_current=None):
    from gi.repository import GLib
    if type(enabled) is not bool:
        raise ValueError("簡繁選項必須是布林值")
    values, names = _get(backend)
    current = "ai-chewing" in names
    if expected_current is not None and current != expected_current:
        raise ValueError("簡繁設定已由其他視窗修改，請重新載入")
    if current == enabled:
        return current
    changed = copy.deepcopy(values)
    retained = [name for name in names if name != "ai-chewing"]
    if enabled:
        retained.append("ai-chewing")
    changed["EnabledIM"] = {str(i): name for i, name in enumerate(retained)} if retained else ""
    backend.call("SetConfig", GLib.Variant("(sv)", (CHTTRANS_URI, _variant(changed))))
    actual = get_default_simplified(backend)
    if actual != enabled:
        raise ValueError("Fcitx 尚未套用簡繁設定，請重新開啟確認")
    return actual
