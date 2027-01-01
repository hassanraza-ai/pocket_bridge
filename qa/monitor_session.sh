#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && -z "${SWAYSOCK:-}" && -z "${WAYLAND_DISPLAY:-}" ]]
export XDG_RUNTIME_DIR="$(mktemp -d)" WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_RENDERER=pixman
printf 'xwayland disable\ndefault_border none\n' > "$XDG_RUNTIME_DIR/config"
sway -c "$XDG_RUNTIME_DIR/config" > "$XDG_RUNTIME_DIR/sway.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..80}; do
    if compgen -G "$XDG_RUNTIME_DIR/sway-ipc.*.sock" >/dev/null && compgen -G "$XDG_RUNTIME_DIR/wayland-?" >/dev/null; then break; fi
    sleep .1
done
export SWAYSOCK="$(find "$XDG_RUNTIME_DIR" -type s -name 'sway-ipc.*.sock' -print -quit)"
export WAYLAND_DISPLAY="$(find "$XDG_RUNTIME_DIR" -type s -name 'wayland-?' -printf '%f' -quit)"
[[ -n "$SWAYSOCK" && -n "$WAYLAND_DISPLAY" ]] || { tail -30 "$XDG_RUNTIME_DIR/sway.log"; exit 1; }
swaymsg -t get_version
swaymsg -t get_outputs
grim -h || true
if [[ "${1:-}" == android ]]; then
    python -m qa.screen_phone
else
    /usr/bin/python3 -m qa.virtual_monitor
fi
