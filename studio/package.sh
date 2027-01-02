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
cp -a dist/PocketBridge "$root"
cp -a "$bundle" "$root/studio"
install -m644 studio/linux_host.py "$root/studio/"
ln -s ../lib/pocketbridge/PocketBridge "$deb/usr/bin/pocketbridge"
install -m644 distribution/pocketbridge.svg "$deb/usr/share/icons/hicolor/scalable/apps/"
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
Version: 0.6.0~alpha1
Architecture: $arch
Maintainer: PocketBridge (github.com/hassanraza-ai/pocket_bridge)
Section: video
Priority: optional
Conflicts: pocketbridge
Depends: libc6
Recommends: pulseaudio-utils
Suggests: v4l2loopback-dkms
Description: PocketBridge Studio desktop and local phone receiver
 Includes Flutter, Rust session management, GTK tools and device helpers.
EOF
bash distribution/install-desktop.sh
sed -i 's/^Depends:.*/& , libgl1, libegl1, libstdc++6, liblzma5, libgl1-mesa-dri/;s/tools ,/tools,/' "$deb/DEBIAN/control"
cp "$deb/usr/bin/pocketbridge-desktop" "$deb/usr/bin/pocketbridge-classic"
sed -i 's|/ui/panel.py|/studio/linux_host.py|' "$deb/usr/bin/pocketbridge-desktop"
pkg="$out/PocketBridge-0.6.0-alpha-linux-$suffix.deb"
dpkg-deb --root-owner-group -Zxz --build "$deb" "$pkg"
test "$(dpkg-deb -f "$pkg" Architecture)" = "$arch"
test ! -e /usr/lib/pocketbridge
sudo apt-get install -y --no-install-recommends "$pkg"
test "$(dpkg-query -W -f='${Version}' pocketbridge-usb-test)" = '0.6.0~alpha1'
PYTHONPATH=. python distribution/check_bundle.py /usr/bin/pocketbridge
cd /tmp
xvfb-run -a dbus-run-session -- bash "$GITHUB_WORKSPACE/studio/qa/linux.sh"
