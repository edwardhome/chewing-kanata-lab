#!/usr/bin/env bash
set -euo pipefail
mode="${1:---check}"
case "$mode" in
  --check|--x11|--wayland-fcitx) ;;
  *) printf '%s\n' '用法：bash test-caret-terminal.sh [--check|--x11|--wayland-fcitx]' >&2; exit 2 ;;
esac
command -v ptyxis >/dev/null || { printf '%s\n' '找不到 Ptyxis。' >&2; exit 1; }
module=/usr/lib/x86_64-linux-gnu/gtk-4.0/4.0.0/immodules/libim-fcitx5.so
[[ -f "$module" ]] || { printf '%s\n' '找不到 Fcitx5 GTK4 模組。' >&2; exit 1; }
if [[ "$mode" == --check ]]; then
  printf '%s\n' 'PASS: Ptyxis 與 Fcitx5 GTK4 模組存在。尚未開啟視窗或更改設定。'
  exit 0
fi
if [[ "$mode" == --x11 ]]; then
  [[ -n "${DISPLAY:-}" ]] || { printf '%s\n' '請在 WorkstationY 的桌面終端機執行；此環境沒有 DISPLAY。' >&2; exit 1; }
  printf '%s\n' '將開啟獨立 XWayland 測試終端機；關閉新視窗即結束測試，原設定不變。'
  exec env GDK_BACKEND=x11 GTK_IM_MODULE=fcitx XMODIFIERS=@im=fcitx ptyxis --standalone
fi
[[ -n "${WAYLAND_DISPLAY:-}" ]] || { printf '%s\n' '請在 WorkstationY 的 Wayland 桌面終端機執行。' >&2; exit 1; }
printf '%s\n' '將開啟獨立 Wayland／Fcitx GTK4 測試終端機；原設定不變。'
exec env GDK_BACKEND=wayland GTK_IM_MODULE=fcitx XMODIFIERS=@im=fcitx ptyxis --standalone
