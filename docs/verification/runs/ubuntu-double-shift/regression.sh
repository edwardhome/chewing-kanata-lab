#!/usr/bin/env bash
set -euo pipefail
base=/work/shift-caret-verify
repo=/work/ubuntu-shift-caret
build="$base/build"
src="$base/source"
adapter="$repo/adapters/fcitx5"
export HOME="$base/regression-home" XDG_CONFIG_HOME="$base/regression-home/config" XDG_DATA_HOME="$base/regression-home/data" XDG_CACHE_HOME="$base/regression-home/cache" TMPDIR="$build/tmp"
mkdir -p "$HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$TMPDIR" "$build/resources" "$build/src/resources"
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
cp "$repo/policy-core/resources/engineering-terms.json" "$build/resources/"
cp "$repo/policy-core/resources/engineering-terms.json" "$build/src/resources/"
for unit in f_hold app_rules engineering_lexicon ollama user_dict_policy; do
 extra=()
 if [[ "$unit" == app_rules || "$unit" == engineering_lexicon || "$unit" == ollama ]]; then extra+=("$adapter/src/fcitx5_json.cpp"); elif [[ "$unit" == user_dict_policy ]]; then extra+=("-ldl"); fi
 g++ -std=c++17 -O2 -UNDEBUG -Wall -Wextra -Werror -pthread -I"$adapter/include" "$adapter/tests/test_fcitx5_$unit.cpp" "$adapter/src/fcitx5_$unit.cpp" "${extra[@]}" -o "$build/unit-$unit"
 timeout 30s "$build/unit-$unit"
done
for test in f_hold parity 140 userphrase; do
 g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$src/src" "$adapter/ubuntu/test_${test}_e2e.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-$test"
 timeout 30s "$build/test-$test" "$base/home-regression-$test"
done
g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$src/src" "$adapter/ubuntu/test_ollama_lifecycle.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-ollama-lifecycle"
for mode in destroy-engine destroy-context edit focus; do timeout 30s "$build/test-ollama-lifecycle" "$base/home-regression-ollama-$mode" "$mode"; done
DESTDIR="$build/stage" cmake --install "$build"
echo 'PASS: final regression and stage'
