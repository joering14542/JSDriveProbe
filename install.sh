#!/bin/bash
[ -n "$BASH_VERSION" ] || exec bash "$0" "$@"   # also works when started with "sh ./install.sh"
# SPDX-License-Identifier: GPL-3.0-or-later
# JSDriveProbe installer.  Run as root:   sudo ./install.sh [--sudo-user NAME]
#   --sudo-user NAME   optional: allow NAME to run the read-only helper (and, if a root-owned
#                      /usr/local/sbin/HDSentinel exists, "HDSentinel -dump") via sudo without a password
# Test installs without root:  DESTDIR=/tmp/stage ./install.sh
set -e
cd "$(dirname "$0")"
APP=/opt/jsdriveprobe
D="${DESTDIR:-}"
SUDO_USER_ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --sudo-user) SUDO_USER_ARG="$2"; shift 2;;
    -h|--help) sed -n 2,7p "$0"; exit 0;;
    *) echo "unknown option: $1" >&2; exit 1;;
  esac
done
if [ -z "$D" ] && [ "$(id -u)" != 0 ]; then
  echo "Please run as root:  sudo ./install.sh" >&2; exit 1
fi
OWN=(); [ -z "$D" ] && OWN=(-o root -g root)
inst() { install "${OWN[@]}" "$@"; }

inst -d -m 0755 "$D$APP" "$D$APP/jsdriveprobe" "$D/usr/local/bin" "$D/usr/local/sbin" \
     "$D/usr/share/applications" "$D/usr/share/icons/hicolor/scalable/apps"
inst -m 0755 jsdp "$D$APP/jsdp"
for f in jsdriveprobe/*.py; do inst -m 0644 "$f" "$D$APP/jsdriveprobe/$(basename "$f")"; done
inst -m 0644 LICENSE README.md "$D$APP/"
inst -m 0755 helper/jsdp-smart-probe "$D/usr/local/sbin/jsdp-smart-probe"
inst -m 0644 packaging/jsdriveprobe.desktop "$D/usr/share/applications/jsdriveprobe.desktop"
inst -m 0644 packaging/icons/hicolor/scalable/apps/jsdriveprobe.svg "$D/usr/share/icons/hicolor/scalable/apps/jsdriveprobe.svg"
ln -sf "$APP/jsdp" "$D/usr/local/bin/jsdp"

if [ -n "$SUDO_USER_ARG" ]; then
  [[ "$SUDO_USER_ARG" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || { echo "invalid user name" >&2; exit 1; }
  mkdir -p "$D/etc/sudoers.d"
  tmp=$(mktemp)
  cat > "$tmp" <<EOF
# JSDriveProbe: password-free, read-only drive queries for $SUDO_USER_ARG
$SUDO_USER_ARG ALL=(root) NOPASSWD: /usr/local/sbin/jsdp-smart-probe
EOF
  HDS=/usr/local/sbin/HDSentinel
  if [ -z "$D" ] && [ -f "$HDS" ] && [ "$(stat -c %U "$HDS")" = root ] && [ $(( 0$(stat -c %a "$HDS") & 022 )) -eq 0 ]; then
    echo "$SUDO_USER_ARG ALL=(root) NOPASSWD: $HDS -dump" >> "$tmp"
  fi
  if [ -z "$D" ]; then
    visudo -cf "$tmp" >/dev/null || { echo "sudoers check failed" >&2; rm -f "$tmp"; exit 1; }
  fi
  install "${OWN[@]}" -m 0440 "$tmp" "$D/etc/sudoers.d/jsdriveprobe"; rm -f "$tmp"
  echo "sudoers rule written: /etc/sudoers.d/jsdriveprobe"
fi

if [ -z "$D" ]; then
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
  command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
fi
echo "JSDriveProbe installed. Start with:  jsdp"
echo "Optional: HDSentinel for Linux (not included) - https://www.hdsentinel.com/hard_disk_sentinel_linux.php"
