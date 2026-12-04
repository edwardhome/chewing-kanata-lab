#!/usr/bin/env bash
# Headless module/global page-width regression; new isolated home required.
set -euo pipefail
source_dir=${1:?Generated source required}
build=${2:?Built addon directory required}
test_home=${3:?New isolated home required}
[[ ! -e "$test_home" ]] || { echo 'Test home must not exist'; exit 1; }
adapter=$(cd "$(dirname "$0")/.." && pwd)
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_native_selection_e2e.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-native-selection"
timeout 30s "$build/test-native-selection" "$test_home"
