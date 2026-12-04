#!/usr/bin/env bash
# Run against a generated source tree and Release addon, without installing it.
set -euo pipefail
source_dir=${1:?Generated source tree required}
build=${2:?Built addon directory required}
test_home=${3:?New isolated test home required}
[[ ! -e "$test_home" ]] || { echo 'Test home must not exist'; exit 1; }
script_dir=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$build/tmp"
export TMPDIR="$build/tmp"
c++ -std=c++17 -O0 -g -UNDEBUG -DFCITX_GETTEXT_DOMAIN='"fcitx5-chewing"' \
  -I"$source_dir/src" $(pkg-config --cflags Fcitx5Core Fcitx5Config chewing) \
  "$script_dir/test_config_preserve_pipeline.cpp" \
  $(pkg-config --libs Fcitx5Core Fcitx5Config chewing) -o "$build/test-config-preserve"
timeout 30s "$build/test-config-preserve" "$test_home" "$build/src/libai-chewing"
