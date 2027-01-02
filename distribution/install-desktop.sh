#!/bin/bash
# Stage the GTK launcher and root-owned helper only in the Linux test DEB.
set -euo pipefail
deb=work/deb
ui=$deb/usr/lib/pocketbridge/ui
mkdir -p "$ui" "$deb/lib/systemd/system"
install -m 0644 qa/check_call.py "$ui/"
install -m 0644 desktop/{control.py,panel.py,panel.css} "$ui/"
install -m 0644 linux_av.py trusted_lan.py "$deb/usr/lib/pocketbridge/"
install -m 0755 desktop/setup_devices.py desktop/open_controller.py "$ui/"
install -m 0644 tablet.py gamepad.py touchpad.py "$ui/"
install -m 0644 desktop/pocketbridge-camera.service "$deb/lib/systemd/system/"
cat > "$deb/usr/bin/pocketbridge-desktop" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 -I /usr/lib/pocketbridge/ui/panel.py
EOF
chmod 0755 "$deb/usr/bin/pocketbridge-desktop"
sed -i 's/^Name=.*/Name=PocketBridge/;s/^Exec=.*/Exec=pocketbridge-desktop/;s/^Terminal=.*/Terminal=false/' "$deb/usr/share/applications/pocketbridge.desktop"
echo 'StartupWMClass=PocketBridge' >> "$deb/usr/share/applications/pocketbridge.desktop"
sed -i 's/^Depends:.*/Depends: libc6 (>= 2.35), python3 (>= 3.10), python3-gi, python3-evdev, gir1.2-gtk-3.0, librsvg2-common, adwaita-icon-theme, pkexec | policykit-1, kmod, iproute2, libsecret-tools/' "$deb/DEBIAN/control"
cat > "$deb/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = remove ] && command -v systemctl >/dev/null 2>&1; then
    systemctl disable pocketbridge-camera.service || true
fi
EOF
cat > "$deb/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi
EOF
cp "$deb/DEBIAN/postinst" "$deb/DEBIAN/postrm"
chmod 0755 "$deb/DEBIAN/"{prerm,postinst,postrm}
