#!/bin/bash
[ -n "$BASH_VERSION" ] || exec bash "$0" "$@"   # also works when started with "sh ./uninstall.sh"
# SPDX-License-Identifier: GPL-3.0-or-later
# Removes JSDriveProbe (run as root). User settings in ~/.config/jsdriveprobe are kept.
set -e
D="${DESTDIR:-}"
if [ -z "$D" ] && [ "$(id -u)" != 0 ]; then echo "Please run as root: sudo ./uninstall.sh" >&2; exit 1; fi
rm -rf "$D/opt/jsdriveprobe"
rm -f "$D/usr/local/bin/jsdp" "$D/usr/local/sbin/jsdp-smart-probe" "$D/etc/sudoers.d/jsdriveprobe" \
      "$D/usr/share/applications/jsdriveprobe.desktop" "$D/usr/share/icons/hicolor/scalable/apps/jsdriveprobe.svg"
echo "JSDriveProbe removed."
