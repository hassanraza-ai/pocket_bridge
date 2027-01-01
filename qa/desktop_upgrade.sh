#!/bin/bash
# Disposable Actions VM only. Exercise maintainer script transitions with the
# exact build under test, without fetching an older package over the network.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
package=pocketbridge-usb-test
unit=/etc/systemd/system/multi-user.target.wants/pocketbridge-camera.service
current="$(find packages -maxdepth 1 -name '*linux*.deb' -print -quit)"
version=$(dpkg-deb -f "$current" Version)
[[ "$version" == '0.4.0~desktop2' ]]
test -L "$unit"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export XDG_CONFIG_HOME="$scratch/config"
mkdir -p "$XDG_CONFIG_HOME/autostart"
setting="$XDG_CONFIG_HOME/autostart/pocketbridge.desktop"
echo 'personal preference' > "$setting"
dpkg-deb -R "$current" "$scratch/old"
sed -i 's/^Version:.*/Version: 0.4.0~desktop1/' "$scratch/old/DEBIAN/control"
echo 'old layout' > "$scratch/old/usr/lib/pocketbridge/ui/legacy-marker"
dpkg-deb --root-owner-group -Zgzip --build "$scratch/old" "$scratch/previous.deb"
sudo dpkg -i "$scratch/previous.deb"
test -e /usr/lib/pocketbridge/ui/legacy-marker
test -L "$unit"
sudo dpkg -i "$current"
[[ "$(dpkg-query -W -f='${Version}' "$package")" == "$version" ]]
test ! -e /usr/lib/pocketbridge/ui/legacy-marker
test -L "$unit"
grep -qx 'personal preference' "$setting"
test -x /usr/bin/pocketbridge-desktop
echo 'DEB downgrade and upgrade fixture preserved the boot opt-in and user file'
