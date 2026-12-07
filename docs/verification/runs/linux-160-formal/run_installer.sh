#!/usr/bin/env bash
set -euo pipefail
base=$1
label=$2
root="$base/linux-160-release-validation"
out="$root/installer-$label"
[[ ! -e "$out" ]]
mkdir -p "$out/home" "$out/tmp"
export HOME="$out/home" XDG_CONFIG_HOME="$out/home/config" XDG_DATA_HOME="$out/home/data" XDG_CACHE_HOME="$out/home/cache" TMPDIR="$out/tmp" PYTHONDONTWRITEBYTECODE=1
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
export AI_CHEWING_TEST_PREVIOUS_BUNDLE="$base/linux-151-installer-verify/previous-150"
export AI_CHEWING_TEST_PREVIOUS_151_BUNDLE="$base/linux-151-installer-verify/previous-151"
export AI_CHEWING_TEST_PREVIOUS_DEV3_BUNDLE="$base/linux-151-installer-verify/previous-dev3"
export AI_CHEWING_TEST_PREVIOUS_DEV4_BUNDLE="$base/linux-151-installer-verify/previous-dev4"
export AI_CHEWING_TEST_PREVIOUS_152_BUNDLE="$base/linux-152-validation/package-extracted/AI-Chewing-Ubuntu24.04-amd64-1.5.2-dev.ubuntu.1"
export AI_CHEWING_TEST_PREVIOUS_160_DEV_BUNDLE="$base/linux-160-validation/package-extracted/AI-Chewing-Ubuntu24.04-amd64-1.6.0-dev.ubuntu.1"
for prior in "$AI_CHEWING_TEST_PREVIOUS_BUNDLE" "$AI_CHEWING_TEST_PREVIOUS_151_BUNDLE" "$AI_CHEWING_TEST_PREVIOUS_DEV3_BUNDLE" "$AI_CHEWING_TEST_PREVIOUS_DEV4_BUNDLE" "$AI_CHEWING_TEST_PREVIOUS_152_BUNDLE" "$AI_CHEWING_TEST_PREVIOUS_160_DEV_BUNDLE"; do
  (cd "$prior" && sha256sum -c SHA256SUMS) > "$out/$(basename "$prior").verify.log"
done
python3 "$base/linux-160-release/packaging/linux/ubuntu24/test_installer.py" "$root/package-extracted/AI-Chewing-Ubuntu24.04-amd64-1.6.0/install-preview.py" > "$out/tests.log" 2>&1
tail -5 "$out/tests.log"
