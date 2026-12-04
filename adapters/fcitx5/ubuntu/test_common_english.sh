#!/usr/bin/env bash
# Run the real public corpus and addon without touching the desktop input method.
set -euo pipefail
source_dir=${1:?Generated source required}
build=${2:?Built addon directory required}
test_home=${3:?New isolated home required}
[[ ! -e "$test_home" ]] || { echo 'Test home must not exist'; exit 1; }
adapter=$(cd "$(dirname "$0")/.." && pwd)
repo=$(cd "$adapter/../.." && pwd)
mkdir -p "$build/tmp" "$build/resources"
export TMPDIR="$build/tmp"
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
cp "$repo/policy-core/resources/engineering-terms.json" "$build/resources/"
cp -r "$repo/policy-core/resources/common-english" "$build/resources/"
# -O1 also avoids the pre-existing GCC 15 std::variant maybe-uninitialized
# false positive in exportUserTermsJson at -O2 with -Werror.
g++ -std=c++17 -O1 -UNDEBUG -Wall -Wextra -Werror -I"$adapter/include" "$adapter/tests/test_fcitx5_common_english.cpp" "$adapter/src/fcitx5_engineering_lexicon.cpp" "$adapter/src/fcitx5_json.cpp" -o "$build/unit-common-english"
timeout 30s "$build/unit-common-english" "$repo/policy-core/resources/common-english/words.tsv"
g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_common_english_e2e.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-common-english"
timeout 30s "$build/test-common-english" "$test_home"
