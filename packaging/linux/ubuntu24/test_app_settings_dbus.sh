#!/bin/bash
# Private D-Bus/Xvfb only; never uses the logged-in desktop's Fcitx service.
set -euo pipefail
test_dir=$(cd "$(dirname "$0")" && pwd)
if [[ "${1:-}" == --inner ]]; then
    fcitx5 --disable=all --enable=dbus,keyboard,ai-chewing,chttrans --keep > "$APP_TEST_OUTPUT/fcitx-private.log" 2>&1 &
    test_fcitx_pid=$!
    trap 'kill "$test_fcitx_pid" 2>/dev/null || true; wait "$test_fcitx_pid" 2>/dev/null || true' EXIT INT TERM
    python3 -B "$test_dir/test_app_settings_dbus.py"
    exit
fi
repo=${1:?Repository path required}
module=${2:?Built module .so path required}
base=${3:?New isolated output directory required}
[[ ! -e "$base" ]] || { echo "Output directory must not exist"; exit 1; }
mkdir -p "$base"/{home/config/fcitx5,home/data/fcitx5/addon,home/data/fcitx5/inputmethod,home/data/applications,home/cache,tmp,runtime}
chmod 700 "$base/runtime"
export HOME="$base/home" XDG_CONFIG_HOME="$base/home/config" XDG_DATA_HOME="$base/home/data" XDG_CACHE_HOME="$base/home/cache" XDG_RUNTIME_DIR="$base/runtime" TMPDIR="$base/tmp" PYTHONDONTWRITEBYTECODE=1
export GDK_BACKEND=x11 GDK_SCALE=1 GDK_DPI_SCALE=1 GIO_USE_VFS=local NO_AT_BRIDGE=1 CKAI_SETTINGS_TEST_ISOLATED=1
export APP_TEST_REPO="$repo" APP_TEST_OUTPUT="$base" APP_TEST_MODULE="$module"
python3 -B "$test_dir/test_app_settings_dbus.py" --setup
dbus-run-session -- xvfb-run -a -s "-screen 0 1366x768x24" bash "$0" --inner > "$base/dbus-gtk.log" 2>&1
cat "$base/dbus-gtk.log"
