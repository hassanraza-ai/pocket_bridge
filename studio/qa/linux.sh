#!/bin/bash
set -eu
export LIBGL_ALWAYS_SOFTWARE=1 GDK_BACKEND=x11
/usr/bin/pocketbridge-desktop > "$RUNNER_TEMP/dashboard.log" 2>&1 &
host=$!
trap 'kill "$host" 2>/dev/null || true' EXIT
for i in {1..40}; do
  if grep -q "Studio dashboard ready" "$RUNNER_TEMP/dashboard.log" && grep -q "Studio telemetry received" "$RUNNER_TEMP/dashboard.log"; then
    sleep 3
    kill -0 "$host"
    pgrep -P "$host" -x pocketbridge
    readlink "/proc/$host/exe" | grep -Fx /usr/lib/pocketbridge/PocketBridge
    ! grep -qE 'Traceback|Unhandled Exception' "$RUNNER_TEMP/dashboard.log" || exit 1
    echo 'Flutter and the Rust-backed receiver are running together'
    exit 0
  fi
  sleep 1
done
grep -E 'Traceback|Error|Exception|failed' "$RUNNER_TEMP/dashboard.log" | tail -10
exit 1
