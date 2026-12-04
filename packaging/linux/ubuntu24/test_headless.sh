#!/usr/bin/env bash
# Run in Noble userspace against a fresh pinned upstream checkout. No installation.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
source_dir=${1:?Pinned upstream checkout required}
build=${2:?New build directory required}
mkdir -p "$build"
[[ -z "$(ls -A "$build")" ]] || { echo 'Build directory must be empty'; exit 1; }
build=$(cd "$build" && pwd)
export HOME="$build/home" XDG_CONFIG_HOME="$build/home/config" XDG_DATA_HOME="$build/home/data" XDG_CACHE_HOME="$build/home/cache" TMPDIR="$build/tmp"
mkdir -p "$HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$TMPDIR"
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
python3 "$repo/adapters/fcitx5/ubuntu/prepare_source.py" "$source_dir"
cmake -S "$source_dir" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "$build" --parallel 2
mkdir -p "$build/resources"
cp "$repo/policy-core/resources/engineering-terms.json" "$build/resources/"
adapter="$repo/adapters/fcitx5"
for unit in f_hold app_rules engineering_lexicon ollama user_dict_policy; do
  extra=()
  if [[ "$unit" == app_rules || "$unit" == engineering_lexicon || "$unit" == ollama ]]; then
    extra+=("$adapter/src/fcitx5_json.cpp")
  elif [[ "$unit" == user_dict_policy ]]; then
    extra+=("-ldl")
  fi
  g++ -std=c++17 -O2 -UNDEBUG -Wall -Wextra -Werror -pthread -I"$adapter/include" "$adapter/tests/test_fcitx5_$unit.cpp" "$adapter/src/fcitx5_$unit.cpp" "${extra[@]}" -o "$build/unit-$unit"
  timeout 30s "$build/unit-$unit"
done
for test in f_hold parity 140 userphrase; do
  g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_${test}_e2e.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-$test"
  timeout 30s "$build/test-$test" "$build/home-$test"
done
g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_ollama_lifecycle.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-ollama-lifecycle"
for mode in destroy-engine destroy-context edit focus; do
  timeout 30s "$build/test-ollama-lifecycle" "$build/home-ollama-$mode" "$mode"
done
"$adapter/ubuntu/test_double_shift_pipeline.sh" "$source_dir" "$build" "$build/home-double-shift"
"$adapter/ubuntu/test_layout_pipeline.sh" "$source_dir" "$build" "$build/home-layout"
"$adapter/ubuntu/test_typing_settings_pipeline.sh" "$source_dir" "$build" "$build/home-typing-settings"
"$adapter/ubuntu/test_initial_letter_pipeline.sh" "$source_dir" "$build" "$build/home-initial-letter"
"$adapter/ubuntu/test_f_unmapped_pipeline.sh" "$source_dir" "$build" "$build/home-f-unmapped"
DESTDIR="$build/stage" cmake --install "$build"
echo 'PASS: release build and headless tests; no desktop installation'
