# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Joern Schlichting
"""Rein lesender Oberflaechentest: liest ein Geraet einmal komplett (dd -> /dev/null) und meldet
Lesefehler und Geschwindigkeit. Es wird nie auf das Geraet geschrieben."""
import os
import re
import select
import subprocess
import time

DEV_RE = re.compile(r'^/dev/(sd[a-z]{1,2}|vd[a-z]{1,2}|mmcblk\d{1,2}|nvme\d{1,2}n\d{1,2})$')
_BYTES_RE = re.compile(r'^(\d+) bytes')
_ERR_RE = re.compile(r'error reading|Input/output error', re.I)


def dd_argv(dev, direct=True):
    """Der Befehl (ohne sudo): nur lesen, bei Fehlern weitermachen, Fortschritt melden."""
    if not DEV_RE.match(dev):
        raise ValueError('invalid device')
    return ['env', 'LC_ALL=C', 'dd', f'if={dev}', 'of=/dev/null', 'bs=1M', 'conv=noerror,sync', 'status=progress'] + \
           (['iflag=direct'] if direct else [])


def _run_once(argv, prefix, stdin, total, progress, cancel):
    pre = list(prefix or [])
    p = subprocess.Popen(pre + argv, stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         env=dict(os.environ, LC_ALL='C'))
    if stdin:
        try:
            p.stdin.write(stdin)
            p.stdin.close()
        except OSError:
            pass
    fd = p.stderr.fileno()
    buf = b''
    t0 = time.time()
    last_t, last_b = t0, 0
    res = {'bytes': 0, 'errors': 0, 'min_mbs': None, 'cancelled': False, 'tail': []}
    killed_at = None
    while True:
        if cancel.is_set() and killed_at is None:
            res['cancelled'] = True
            killed_at = time.time()
            p.terminate()
        if killed_at and time.time() - killed_at > 4 and p.poll() is None:
            p.kill()
        r, _w, _x = select.select([fd], [], [], 0.4)
        if r:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb'[\r\n]', buf)
            buf = parts.pop()
            for raw in parts:
                line = raw.decode('utf-8', 'replace').strip()
                if not line:
                    continue
                m = _BYTES_RE.match(line)
                if m:
                    b = int(m.group(1))
                    now = time.time()
                    res['bytes'] = max(res['bytes'], b)
                    if now - last_t >= 0.5 and b > last_b:
                        mbs = (b - last_b) / (now - last_t) / 1e6
                        if res['min_mbs'] is None or mbs < res['min_mbs']:
                            res['min_mbs'] = mbs
                        last_t, last_b = now, b
                    if progress:
                        progress(b, total)
                else:
                    res['tail'].append(line)
                    del res['tail'][:-8]
                    if _ERR_RE.search(line):
                        res['errors'] += 1
        elif p.poll() is not None:
            break
    p.wait()
    res['rc'] = p.returncode
    res['seconds'] = max(time.time() - t0, 0.001)
    res['avg_mbs'] = res['bytes'] / res['seconds'] / 1e6 if res['bytes'] else 0.0
    return res


def run(dev, total, prefix=None, stdin=None, progress=None, cancel=None, argv=None):
    """Fuehrt den Lesetest aus und liefert ein Ergebnis-Dict (bytes, seconds, avg_mbs, min_mbs,
    errors, cancelled, rc, tail, total, complete). Ohne O_DIRECT als Rueckfall."""
    import threading
    cancel = cancel or threading.Event()
    res = _run_once(argv or dd_argv(dev, True), prefix, stdin, total, progress, cancel)
    if argv is None and not res['bytes'] and not res['cancelled'] and res['rc'] != 0 and \
            any('invalid argument' in t.lower() for t in res['tail']):
        res = _run_once(dd_argv(dev, False), prefix, stdin, total, progress, cancel)
    res['total'] = total
    res['complete'] = res['rc'] == 0 and bool(total) and res['bytes'] >= total - 2 * 1048576 and not res['cancelled']
    return res
