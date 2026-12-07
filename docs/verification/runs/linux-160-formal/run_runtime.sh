#!/usr/bin/env bash
set -euo pipefail
base=$1
label=$2
repo="$base/linux-160-release"
root="$base/linux-160-release-validation"
bundle="$root/package-extracted/AI-Chewing-Ubuntu24.04-amd64-1.6.0"
bash "$repo/packaging/linux/ubuntu24/test_letter_variants_dbus.sh" "$repo" "$bundle/libai-chewing.so" "$root/dbus-$label" > "$root/dbus-$label.log" 2>&1
export HOME="$root/installer-$label/home"
export XDG_CONFIG_HOME="$HOME/config" XDG_DATA_HOME="$HOME/data" XDG_CACHE_HOME="$HOME/cache" TMPDIR="$root/installer-$label/tmp"
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
"$base/linux-letter-engine-verify/test-letter-variants-final" "$root/pipeline-$label" "$bundle/libai-chewing" "$root/dbus-$label/gui-saved-letter-variants.json" > "$root/pipeline-$label.log" 2>&1
tail -n 4 "$root/pipeline-$label.log"
