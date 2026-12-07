#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")/../../.." && pwd)
output=${1:?New output directory required}
[[ ! -e "$output" ]] || exit 2
mkdir -p "$output/home" "$output/tmp" "$output/logs"
export HOME="$output/home" XDG_CONFIG_HOME="$output/home/config" XDG_DATA_HOME="$output/home/data" XDG_CACHE_HOME="$output/home/cache" TMPDIR="$output/tmp" PYTHONDONTWRITEBYTECODE=1
for suite in settings_store app_rules keybindings engineering_exchange check_update letter_variants; do
  python3 "$root/packaging/linux/ubuntu24/test_$suite.py" >"$output/logs/$suite.log" 2>&1
  echo "$suite PASS"
done
