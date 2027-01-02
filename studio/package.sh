#!/bin/bash
# Package from a fresh, staged Rust receiver build.
set -euo pipefail
bundle=$(realpath "$1")
out=$(realpath "$2")
arch=$(dpkg --print-architecture)
case "$arch" in
  amd64) suffix=x86_64 ;;
  arm64) suffix=arm64 ;;
  *) exit 1 ;;
esac
deb=work/deb
root=$deb/usr/lib/pocketbridge
mkdir -p "$deb/DEBIAN" "$deb/usr/"{bin,lib,share/applications,share/icons/hicolor/scalable/apps}
cp -a "$bundle" "$root"
install -m755 receiver/target/release/pocketbridge-receiver "$root/PocketBridge"
for name in pocketbridge pocketbridge-desktop; do
  ln -s ../lib/pocketbridge/PocketBridge "$deb/usr/bin/$name"
done
install -m644 distribution/pocketbridge.svg "$deb/usr/share/icons/hicolor/scalable/apps/"
install -Dm644 desktop/pocketbridge-camera.service "$deb/lib/systemd/system/pocketbridge-camera.service"
cat > "$deb/usr/share/applications/pocketbridge.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=PocketBridge
Exec=pocketbridge-desktop
Icon=pocketbridge
Terminal=false
Categories=AudioVideo;Utility;
EOF
cat > "$deb/DEBIAN/control" <<EOF
Package: pocketbridge-usb-test
Version: 0.7.0~alpha1
Architecture: $arch
Maintainer: PocketBridge (github.com/hassanraza-ai/pocket_bridge)
Section: video
Priority: optional
Conflicts: pocketbridge
Depends: libc6 (>= 2.35), libgtk-3-0, libgl1, libegl1, libstdc++6, liblzma5, libgl1-mesa-dri, pkexec | policykit-1, iproute2, kmod, libsecret-tools, ffmpeg, pulseaudio-utils
Suggests: v4l2loopback-dkms, grim
Description: PocketBridge Studio desktop and local phone receiver
 Flutter dashboard and Rust receiver for Linux.
EOF
pkg="$out/PocketBridge-0.7.0-alpha-linux-$suffix.deb"
dpkg-deb --root-owner-group -Zxz --build "$deb" "$pkg"
test "$(dpkg-deb -f "$pkg" Architecture)" = "$arch"
test ! -e /usr/lib/pocketbridge
sudo apt-get install -y --no-install-recommends "$pkg"
test "$(dpkg-query -W -f='${Version}' pocketbridge-usb-test)" = '0.7.0~alpha1'
dpkg -L pocketbridge-usb-test > "$RUNNER_TEMP/package-files"
if grep -Ei 'python|\.py[co]?$' "$RUNNER_TEMP/package-files"; then exit 1; fi
for exe in PocketBridge pocketbridge; do
  ldd "/usr/lib/pocketbridge/$exe" > "$RUNNER_TEMP/deps"
  if grep -Ei 'not found|python' "$RUNNER_TEMP/deps"; then exit 1; fi
done
cd /tmp
xvfb-run -a dbus-run-session -- bash "$GITHUB_WORKSPACE/studio/qa/linux.sh"
