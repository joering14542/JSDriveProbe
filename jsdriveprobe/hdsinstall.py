# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Joern Schlichting
"""Optionaler Download der HDSentinel-Konsolenversion (nur auf ausdruecklichen Wunsch des Benutzers).

Es wird nichts mitgeliefert: die Datei wird von der Herstellerseite geladen, geprueft und in einen
benutzereigenen Ordner entpackt (ohne Root-Rechte).
"""
import io
import os
import platform
import re
import stat
import urllib.request
import zipfile

BASE = 'https://www.hdsentinel.com/'
PAGE = BASE + 'hard_disk_sentinel_linux.php'
FALLBACK = {'x64': BASE + 'hdslin/hdsentinel-020c-x64.zip', 'armv8': BASE + 'hdslin/hdsentinel-armv8.zip'}
MAX_BYTES = 30 * 1024 * 1024
UA = 'JSDriveProbe'


def arch():
    """'x64' / 'armv8' oder None, wenn es fuer diese CPU keine ZIP-Version gibt."""
    return {'x86_64': 'x64', 'amd64': 'x64', 'aarch64': 'armv8', 'arm64': 'armv8'}.get(platform.machine().lower())


def pick_url(html, a):
    """Waehlt aus dem Seitentext die neueste ZIP-Datei fuer die Architektur (z.B. hdsentinel-020c-x64.zip)."""
    found = set(re.findall(r'hdslin/(hdsentinel-(\d+[a-z]?)-' + re.escape(a) + r'\.zip)', html, re.I))
    if not found:
        found = set(re.findall(r'hdslin/(hdsentinel-()' + re.escape(a) + r'\.zip)', html, re.I))
    if not found:
        return None
    best = max(found, key=lambda t: t[1])
    return BASE + 'hdslin/' + best[0]


def ver_key(v):
    """'0.20c', '020c' oder 'hdsentinel-020c-x64.zip' -> (20, 'c') zum Vergleichen; None wenn unlesbar."""
    m = re.search(r'(\d+(?:\.\d+)?)([a-z]?)(?![a-z0-9])', (v or '').lower().replace('hdsentinel-', ''))
    if not m:
        return None
    return int(m.group(1).replace('.', '')), m.group(2)


def latest():
    """(url, versionstext) der neuesten ZIP-Datei auf der Herstellerseite; Fehler werden nicht abgefangen."""
    a = arch()
    if not a:
        raise RuntimeError('unsupported-arch')
    url = pick_url(_get(PAGE, 2 * 1024 * 1024).decode('utf-8', 'replace'), a)
    if not url:
        raise RuntimeError('no-download-found')
    m = re.search(r'hdsentinel-(\d+[a-z]?)-', url)
    return url, (m.group(1) if m else '')


def _get(url, limit=MAX_BYTES):
    if not url.startswith('https://'):
        raise ValueError('nur https')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Datei zu gross')
    return data


def resolve_url(a):
    """Aktuelle Download-Adresse von der Herstellerseite; bei Fehlern die bekannte Adresse."""
    try:
        url = pick_url(_get(PAGE, 2 * 1024 * 1024).decode('utf-8', 'replace'), a)
        if url:
            return url
    except Exception:
        pass
    return FALLBACK.get(a)


def extract_binary(zdata, dest_dir):
    """Packt nur die Datei 'HDSentinel' aus dem ZIP nach dest_dir (ausfuehrbar). Gibt den Pfad zurueck."""
    with zipfile.ZipFile(io.BytesIO(zdata)) as z:
        names = [n for n in z.namelist() if os.path.basename(n).lower() == 'hdsentinel' and not n.endswith('/')]
        if not names:
            raise ValueError('HDSentinel nicht im ZIP')
        data = z.read(names[0])
    if data[:4] != b'\x7fELF':
        raise ValueError('keine ausfuehrbare Linux-Datei')
    os.makedirs(dest_dir, exist_ok=True)
    target = os.path.join(dest_dir, 'HDSentinel')
    tmp = target + '.part'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.chmod(tmp, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
    os.replace(tmp, target)
    return target


def install(dest_dir, progress=None):
    """Kompletter Ablauf; liefert (pfad, url). Wirft Exception mit lesbarer Meldung."""
    a = arch()
    if not a:
        raise RuntimeError('unsupported-arch')
    if progress:
        progress('url')
    url = resolve_url(a)
    if progress:
        progress('download')
    return extract_binary(_get(url), dest_dir), url
