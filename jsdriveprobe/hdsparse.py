# SPDX-License-Identifier: GPL-3.0-or-later
"""Parser fuer die Textausgabe von HDSentinel (-dump bzw. -r report.txt)."""
import re

KEY_RE = re.compile(r'^\s+(\S.*?)[ ]+(?:\. )*\.[ ]*:[ ]?(.*)$')
HEAD_RE = re.compile(r'^\s*-- Physical Disk Information - Disk: #(\d+): (.*?) --\s*$')
PART_RE = re.compile(r'^\s*-- Partition Information --')
GEN_RE = re.compile(r'^\s*-- General Information --')


def decode(raw: bytes) -> str:
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('latin-1')


def num(s, default=None):
    """Erste (ganze oder Dezimal-)Zahl aus einem String, z.B. '31 °C' -> 31."""
    if s is None:
        return default
    m = re.search(r'-?\d[\d,]*(?:\.\d+)?', s)
    if not m:
        return default
    t = m.group(0).replace(',', '')
    return float(t) if '.' in t else int(t)


class Disk:
    def __init__(self, number, title):
        self.number = number
        self.title = title
        self.summary = {}          # Schluessel -> Wert (Hard Disk Summary)
        self.text = []             # Statustext
        self.sections = []         # [(Name, [(key, value)])]
        self.smart_header = []
        self.smart = []            # Zeilen: dict
        self.smart_kind = 'ata'

    # ---- bequeme Zugriffe
    def get(self, key, default=''):
        if key in self.summary:
            return self.summary[key]
        for _, items in self.sections:
            for k, v in items:
                if k == key:
                    return v
        return default

    @property
    def device(self):
        return self.summary.get('Hard Disk Device', '')

    @property
    def model(self):
        return self.summary.get('Hard Disk Model ID', self.title)

    @property
    def serial(self):
        return self.summary.get('Hard Disk Serial Number', '')

    @property
    def size_gb(self):
        mb = num(self.summary.get('Total Size'))
        return None if mb is None else mb / 1024.0

    @property
    def temperature(self):
        return num(self.summary.get('Current Temperature'))

    @property
    def max_temperature(self):
        return num(self.summary.get('Maximum Temperature (during Entire Lifespan)'))

    def _pct(self, key):
        v = self.summary.get(key, '')
        m = re.search(r'(\d+)\s*%\s*(?:\((.*?)\))?', v)
        if not m:
            return None, v.strip()
        return int(m.group(1)), (m.group(2) or '')

    @property
    def health(self):
        return self._pct('Health')

    @property
    def performance(self):
        return self._pct('Performance')

    @property
    def nosmart(self):
        """Geraet ohne S.M.A.R.T. (z.B. USB-Stick): keine Gesundheitsbewertung moeglich."""
        return self.summary.get('S.M.A.R.T. Support', '').lower() == 'not available'

    @property
    def kind(self):
        iface = self.summary.get('Interface', '')
        if self.nosmart:
            return 'USB' if 'usb' in iface.lower() else 'Flash'
        if 'nvme' in iface.lower():
            return 'NVMe'
        blob = ' '.join(self.text).lower()
        rot = self.get('Nominal Media Rotation Rate').lower()
        if 'solid state' in blob or 'non-rotating' in rot:
            return 'SSD'
        return 'HDD'

    def level(self):
        """'good' | 'warn' | 'bad' | 'unknown' anhand der Gesundheit."""
        pct, word = self.health
        if pct is None:
            return 'unknown'
        w = word.lower()
        if w in ('excellent', 'good') or pct >= 70:
            return 'good'
        if w in ('fair', 'warning') or pct >= 40:
            return 'warn'
        return 'bad'


def _split_columns(header, names):
    pos = []
    for n in names:
        i = header.find(n)
        pos.append(i)
    return pos


def _parse_smart(lines, disk):
    # lines: Tabellenzeilen ab Kopfzeile
    if not lines:
        return
    head = lines[0]
    rows = [l for l in lines[1:] if l.strip()]
    if head.startswith('No.'):
        disk.smart_kind = 'ata'
        cols = ['No.', 'Attribute', 'Thre', 'Value', 'Worst', 'Data', 'Status', 'Flags']
        pos = _split_columns(head, cols)
        disk.smart_header = ['No.', 'Attribute', 'Threshold', 'Value', 'Worst', 'Data', 'Status', 'Flags']
        for r in rows:
            cells = []
            for i, p in enumerate(pos):
                end = pos[i + 1] if i + 1 < len(pos) else len(r)
                cells.append(r[p:end].strip() if p >= 0 else '')
            disk.smart.append(dict(zip(['no', 'name', 'thr', 'value', 'worst', 'data', 'status', 'flags'], cells)))
    else:
        disk.smart_kind = 'nvme'
        disk.smart_header = ['Attribute', 'Threshold', 'Value']
        for r in rows:
            m = re.match(r'^(.*?\S)\s{2,}(.*)$', r)
            if not m:
                continue
            toks = m.group(2).split()
            val = toks[-1]
            thr = toks[0] if len(toks) > 1 else ''
            disk.smart.append({'no': '', 'name': m.group(1), 'thr': thr, 'value': val,
                               'worst': '', 'data': val, 'status': '', 'flags': ''})


def parse_partitions(lines):
    parts = []
    head = None
    for l in lines:
        if l.startswith('Logical Drive'):
            head = l
            continue
        if head is None or not l.strip():
            continue
        names = ['Logical Drive', 'Total Space', 'Free Space', 'Free Space %', 'Used Space',
                 'Disk', 'Block Size', 'Files', 'File System']
        pos = [head.find(n) for n in names]
        pos[2] = head.find('Free Space')
        cells = []
        for i, p in enumerate(pos):
            end = pos[i + 1] if i + 1 < len(pos) else len(l)
            cells.append(l[p:end].strip() if p >= 0 else '')
        d = dict(zip(['name', 'total', 'free', 'freepct', 'used', 'disk', 'block', 'files', 'fs'], cells))
        d['total_mb'] = num(d['total'], 0)
        d['free_mb'] = num(d['free'], 0)
        parts.append(d)
    return parts


def parse_report(text):
    """Gibt (general: dict, disks: [Disk], partitions: [dict]) zurueck."""
    general, disks, parts = {}, [], []
    lines = text.splitlines()
    mode = None
    disk = None
    section = None
    smart_lines = None
    part_lines = []
    for i, line in enumerate(lines):
        if GEN_RE.match(line):
            mode = 'gen'
            continue
        m = HEAD_RE.match(line)
        if m:
            if smart_lines is not None and disk:
                _parse_smart(smart_lines, disk)
            smart_lines = None
            disk = Disk(int(m.group(1)), m.group(2))
            disks.append(disk)
            section = ('Hard Disk Summary', [])
            mode = 'disk'
            continue
        if PART_RE.match(line):
            if smart_lines is not None and disk:
                _parse_smart(smart_lines, disk)
            smart_lines = None
            mode = 'part'
            continue
        if mode == 'part':
            part_lines.append(line)
            continue
        if mode == 'gen':
            km = KEY_RE.match(line)
            if km:
                general[km.group(1).strip()] = km.group(2).strip()
            continue
        if mode != 'disk':
            continue
        # Abschnittsueberschrift?
        if re.match(r'^   \S', line) and i + 1 < len(lines) and re.match(r'^\s+-{3,}\s*$', lines[i + 1]):
            if smart_lines is not None:
                _parse_smart(smart_lines, disk)
                smart_lines = None
            name = line.strip()
            if name.startswith('S.M.A.R.T.') and 'Details' not in name:
                smart_lines = []
                section = None
            else:
                section = (name, [])
                if name != 'Hard Disk Summary':
                    disk.sections.append(section)
            continue
        if re.match(r'^\s+-{3,}\s*$', line):
            continue
        if smart_lines is not None:
            if line.strip() or smart_lines:
                smart_lines.append(line)
            continue
        if section is None:
            continue
        km = KEY_RE.match(line)
        if km:
            k, v = km.group(1).strip(), km.group(2).strip()
            if section[0] == 'Hard Disk Summary':
                disk.summary[k] = v
            else:
                section[1].append((k, v))
        elif section[0] == 'Hard Disk Summary' and line.strip():
            disk.text.append(line.strip())
    if smart_lines is not None and disk:
        _parse_smart(smart_lines, disk)
    parts = parse_partitions(part_lines)
    return general, disks, parts
