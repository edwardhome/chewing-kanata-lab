#!/usr/bin/env bash
# Compile once in Noble; replay the same binaries/module on host with fresh homes.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
source_dir=${1:?Generated source required}
build=${2:?Built addon directory required}
label=${3:?Unique test-run label required}
mode=${4:-reuse}
[[ "$label" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
runroot="$build/validation-$label"
[[ ! -e "$runroot" ]] || { echo 'Run directory must not exist'; exit 1; }
mkdir -p "$runroot/home" "$runroot/tmp" "$runroot/logs"
export HOME="$runroot/home" XDG_CONFIG_HOME="$runroot/home/config" XDG_DATA_HOME="$runroot/home/data" XDG_CACHE_HOME="$runroot/home/cache" TMPDIR="$runroot/tmp" PYTHONDONTWRITEBYTECODE=1
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
adapter="$repo/adapters/fcitx5"
run() { local name=$1; shift; echo "RUN $name"; timeout 90s "$@" 2>&1 | tee "$runroot/logs/$name.log"; echo "$name PASS" >> "$runroot/results.txt"; }
python3 "$adapter/ubuntu/generate_managed_fixtures.py" "$runroot/managed-fixtures"
if [[ "$mode" == compile ]]; then
 for unit in f_hold app_rules engineering_lexicon ollama user_dict_policy common_english managed_lexicon letter_variants; do
  extra=(); src="$adapter/src/fcitx5_$unit.cpp"
  case "$unit" in
   app_rules|engineering_lexicon|ollama) extra+=("$adapter/src/fcitx5_json.cpp");;
   user_dict_policy) extra+=(-ldl);;
   common_english|managed_lexicon|letter_variants) src="$adapter/src/fcitx5_engineering_lexicon.cpp"; extra+=("$adapter/src/fcitx5_json.cpp");;
  esac
  g++ -std=c++17 -O1 -UNDEBUG -Wall -Wextra -Werror -pthread -I"$adapter/include" "$adapter/tests/test_fcitx5_$unit.cpp" "$src" "${extra[@]}" -o "$build/unit-$unit"
 done
 g++ -std=c++17 -O1 -UNDEBUG -Wall -Wextra -Werror -I"$adapter/include" "$adapter/tests/test_fcitx5_shortcuts.cpp" $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing xkbcommon) -o "$build/unit-shortcuts"
 for test in f_hold parity 140 userphrase common_english managed_lexicon native_selection; do
  g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_${test}_e2e.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-$test"
 done
 for test in ollama_lifecycle isolated_context; do
  g++ -std=c++17 -O0 -g -UNDEBUG -pthread -DFCITX_INSTALL_LOCALEDIR='"/usr/local/share/locale"' -I"$source_dir/src" "$adapter/ubuntu/test_${test}.cpp" "$build"/src/CMakeFiles/ai-chewing.dir/*.o $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-$test"
 done
 g++ -std=c++17 -O0 -g -UNDEBUG -pthread -I"$source_dir/src" "$adapter/ubuntu/test_packaged_module.cpp" $(pkg-config --cflags --libs Fcitx5Core Fcitx5Config chewing) -ldl -o "$build/test-packaged_module"
 for test in double_shift layout typing_settings initial_letter f_unmapped app_rules config_preserve shortcuts recovery ascii_f letter_variants; do
  c++ -std=c++17 -O0 -g -UNDEBUG -DFCITX_GETTEXT_DOMAIN='"fcitx5-chewing"' -I"$source_dir/src" $(pkg-config --cflags Fcitx5Core Fcitx5Config chewing) "$adapter/ubuntu/test_${test}_pipeline.cpp" $(pkg-config --libs Fcitx5Core Fcitx5Config chewing) -o "$build/pipeline-$test"
 done
fi
for unit in f_hold app_rules engineering_lexicon ollama user_dict_policy shortcuts; do run "unit-$unit" "$build/unit-$unit"; done
run unit-common_english "$build/unit-common_english" "$repo/policy-core/resources/common-english/words.tsv"
run unit-managed_lexicon "$build/unit-managed_lexicon" "$runroot/managed-fixtures"
run unit-letter_variants "$build/unit-letter_variants" "$runroot/letter-variants"
run backend python3 "$repo/packaging/linux/ubuntu24/test_lexicon_manager.py"
for test in f_hold parity 140 userphrase common_english native_selection; do run "e2e-$test" "$build/test-$test" "$runroot/home-$test"; done
run e2e-managed_lexicon "$build/test-managed_lexicon" "$runroot/home-managed" "$runroot/managed-fixtures"
for phase in destroy-engine destroy-context edit focus; do run "ollama-$phase" "$build/test-ollama_lifecycle" "$runroot/home-ollama-$phase" "$phase"; done
for test in double_shift layout typing_settings initial_letter f_unmapped app_rules config_preserve shortcuts recovery ascii_f letter_variants; do run "pipeline-$test" "$build/pipeline-$test" "$runroot/home-$test-pipeline" "$build/src/libai-chewing"; done
run isolated-context "$build/test-isolated_context" "$build/src/libai-chewing.so" "$runroot/home-isolated"
run packaged-module "$build/test-packaged_module" "$build/src/libai-chewing.so" "$runroot/home-packaged"
sha256sum "$build/src/libai-chewing.so" > "$runroot/module.sha256"
echo 'PASS: all final headless suites completed'
