#!/bin/bash
# Disposable Linux runner only. No route or forwarding changes in the host namespace.
set -euo pipefail
temp=$(mktemp -d)
runner=$(id -un)
python=$(command -v python)
script=qa/tether_route.py
if [[ "${1:-}" == av ]]; then script=qa/av_browser.py; fi
cleanup() {
    for ns in pbpc pbphone pbup; do
        sudo ip netns pids "$ns" | xargs -r sudo kill || true
        sudo ip netns del "$ns" || true
    done
    rm -rf "$temp"
}
for ns in pbpc pbphone pbup; do
    sudo ip netns add "$ns"
    sudo ip -n "$ns" link set lo up
done
trap cleanup EXIT
sudo ip -n pbpc link add tether0 type veth peer phone0 netns pbphone
sudo ip -n pbphone link add mobile0 type veth peer upstream0 netns pbup
setup_link() {
    sudo ip -n "$1" address add "$3" dev "$2"
    sudo ip -n "$1" link set "$2" up
}
setup_link pbpc tether0 192.168.42.10/24
setup_link pbphone phone0 192.168.42.1/24
setup_link pbphone mobile0 198.51.100.1/24
setup_link pbup upstream0 198.51.100.2/24
sudo ip netns exec pbphone sysctl -qw net.ipv4.ip_forward=1
sudo ip -n pbpc route add default via 192.168.42.1
sudo ip -n pbup route add 192.168.42.0/24 via 198.51.100.1
run_peer() {
    sudo ip netns exec "$1" sudo -u "$runner" env XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" LD_LIBRARY_PATH="$(dirname "$python")/../lib" "$python" "$script" "$1" "$temp"
}
run_peer pbup &
up=$!
run_peer pbphone &
phone=$!
run_peer pbpc
wait "$phone"
wait "$up"
