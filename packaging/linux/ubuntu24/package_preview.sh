#!/usr/bin/env bash
# Package an already-tested Noble build; no user-local or system installation.
set -euo pipefail
root=$(cd "$(dirname "$0")/../../.." && pwd)
exec python3 "$root/packaging/linux/ubuntu24/package_preview.py" "$@"
