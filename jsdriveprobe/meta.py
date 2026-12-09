# SPDX-License-Identifier: GPL-3.0-or-later
"""Zentrale Programmangaben (Name, Version, Autor, Links)."""
NAME = 'JSDriveProbe'
CMD = 'jsdp'
VERSION = '0.2.2'
RELEASE_DATE = '2026-12-09'
YEAR = '2026'
AUTHOR = 'Joern Schlichting'
LICENSE = 'GPL-3.0-or-later'
PROJECT_URL = 'https://github.com/joering14542/JSDriveProbe'
HDSENTINEL_URL = 'https://www.hdsentinel.com/hard_disk_sentinel_linux.php'
APP_ID = 'io.github.joering14542.JSDriveProbe'

MIN_GTK = (4, 10)   # Gtk.FileDialog / Gtk.AlertDialog / Gtk.UriLauncher


def gtk_message(major, minor, micro=0):
    """Fehlermeldung (DE/EN), wenn GTK zu alt ist, sonst None."""
    if (major, minor) >= MIN_GTK:
        return None
    need = '.'.join(map(str, MIN_GTK))
    have = f'{major}.{minor}.{micro}'
    return (f'{NAME} benötigt GTK {need} oder neuer (gefunden: {have}).\n'
            f'Bitte das System aktualisieren, z. B. Debian 13, Ubuntu 24.04, Linux Mint 22 oder Fedora 39+.\n\n'
            f'{NAME} requires GTK {need} or newer (found: {have}).\n'
            f'Please update your system, e.g. Debian 13, Ubuntu 24.04, Linux Mint 22 or Fedora 39+.')
