#!/usr/bin/env bash
# Build and validate in Noble userspace. No desktop installation.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
source_dir=${1:?Fresh pinned upstream checkout required}
build=${2:?New build directory required}
mkdir -p "$build"
[[ -z "$(ls -A "$build")" ]] || { echo 'Build directory must be empty'; exit 1; }
build=$(cd "$build" && pwd)
export HOME="$build/build-home" XDG_CONFIG_HOME="$build/build-home/config" XDG_DATA_HOME="$build/build-home/data" XDG_CACHE_HOME="$build/build-home/cache" TMPDIR="$build/tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$TMPDIR"
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
python3 "$repo/adapters/fcitx5/ubuntu/prepare_source.py" "$source_dir"
cmake -S "$source_dir" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "$build" --parallel 2
python3 "$repo/packaging/linux/ubuntu24/prepare_resources.py" "$build/src/resources"
# Object-linked harnesses resolve their executable; dynamic pipelines resolve src/.
ln -s src/resources "$build/resources"
bash "$repo/packaging/linux/ubuntu24/run_final_tests.sh" "$source_dir" "$build" noble compile
DESTDIR="$build/stage" cmake --install "$build"
echo 'PASS: release build and complete headless tests; no desktop installation'
