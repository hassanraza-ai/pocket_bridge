#!/bin/bash
set -euo pipefail
machine=$(uname -m)
case "$machine" in
  x86_64) arch=amd64; suffix=x86_64; runtime=617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46 ;;
  aarch64) arch=arm64; suffix=arm64; runtime=9a72a744d221576c9347ec074243acc5c3c7568896b12714e0e82e9f0bf47900 ;;
  *) echo "Unsupported machine $machine" >&2; exit 1 ;;
esac
test "$(dpkg --print-architecture)" = "$arch"
base=PocketBridge-0.5.0-alpha-linux-$suffix
if [[ "${PB_USB_TEST:-}" == 1 && "$arch" == amd64 ]]; then base=PocketBridge-USB-test-linux-x86_64; fi
root=work/AppDir
mkdir -p "$root"/usr/{bin,lib,share/applications,share/icons/hicolor/scalable/apps}
cp -a dist/PocketBridge "$root/usr/lib/pocketbridge"
ln -s ../lib/pocketbridge/PocketBridge "$root/usr/bin/pocketbridge"
cat > "$root/usr/share/applications/pocketbridge.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=PocketBridge Alpha
Exec=pocketbridge
Icon=pocketbridge
Terminal=true
Categories=AudioVideo;Utility;
EOF
cp distribution/pocketbridge.svg "$root/usr/share/icons/hicolor/scalable/apps/"
mkdir -p work/deb/DEBIAN
cp -a "$root/usr" work/deb/
cat > work/deb/DEBIAN/control <<EOF
Package: pocketbridge
Architecture: $arch
Version: 0.5.0~alpha1
Maintainer: PocketBridge (github.com/hassanraza-ai/pocket_bridge)
Section: video
Priority: optional
Depends: libc6 (>= 2.35)
Recommends: pulseaudio-utils
Description: Use phone peripherals on a computer over a trusted local connection
 Experimental receiver with a local browser dashboard.
EOF
if [[ "${PB_USB_TEST:-}" == 1 ]]; then
  sed -i 's/^Package: pocketbridge$/Package: pocketbridge-usb-test/;s/^Version:.*/Version: 0.5.0~alpha1/;s/^Recommends:.*/Conflicts: pocketbridge\nRecommends: pulseaudio-utils\nSuggests: v4l2loopback-dkms/' work/deb/DEBIAN/control
  bash distribution/install-desktop.sh
fi
dpkg-deb --root-owner-group -Zxz --build work/deb "packages/$base.deb"
if [[ "${PB_USB_TEST:-}" == 1 ]]; then
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends "./packages/$base.deb"
else
  sudo dpkg -i "packages/$base.deb"
fi
PYTHONPATH=. python distribution/check_bundle.py /usr/bin/pocketbridge
if [[ "${PB_USB_TEST:-}" == 1 ]]; then exit 0; fi
sudo dpkg --remove pocketbridge
test ! -e /usr/bin/pocketbridge
cp "$root/usr/share/applications/pocketbridge.desktop" "$root/"
cp distribution/pocketbridge.svg "$root/"
ln -s pocketbridge.svg "$root/.DirIcon"
cat > "$root/AppRun" <<'EOF'
#!/bin/sh
exec "$(dirname "$0")/usr/lib/pocketbridge/PocketBridge" "$@"
EOF
chmod +x "$root/AppRun"
curl -fsSL --retry 3 -o work/runtime "https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-$machine"
echo "$runtime  work/runtime" | sha256sum -c -
mksquashfs "$root" work/fs.squashfs -all-root -noappend -no-progress -comp zstd -b 1M
cat work/runtime work/fs.squashfs > "packages/$base.AppImage"
chmod +x "packages/$base.AppImage"
"packages/$base.AppImage" --appimage-extract >/dev/null
PYTHONPATH=. python distribution/check_bundle.py squashfs-root/AppRun
"packages/$base.AppImage" --appimage-extract-and-run --help
