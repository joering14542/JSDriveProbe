# SPDX-License-Identifier: GPL-3.0-or-later
"""smartctl-Backend: liest `smartctl -x -j` und erzeugt einen Bericht im
HDSentinel-Textformat (damit Parser, GUI und Offline-Laden unveraendert bleiben).

Gesundheit/Leistung in Prozent sind NAEHERUNGEN (eigene Heuristik), keine
HDSentinel-Werte.
"""
import json
import i18n
from i18n import _
import math
import os
import re
import shutil
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

WRAPPER = next((w for w in ('/usr/local/sbin/jsdp-smart-probe', '/usr/local/sbin/smart-probe')
                if os.access(w, os.X_OK)), '/usr/local/sbin/jsdp-smart-probe')
# Reihenfolge der Versuche bei USB-Gehaeusen ('' = smartctl-Automatik)
USB_TYPES = ['', 'sat', 'sntrealtek', 'sntjmicron', 'sntasmedia']
MIB = 1048576


def smartctl_path():
    for c in ('/usr/sbin/smartctl', '/usr/bin/smartctl', shutil.which('smartctl') or ''):
        if c and os.access(c, os.X_OK):
            return c
    return None


def exec_path():
    """Programm, das per sudo aufgerufen wird (fuer die Passwortpruefung)."""
    if os.access(WRAPPER, os.X_OK):
        return WRAPPER
    return smartctl_path()


def probe_argv(dev, typ):
    if os.access(WRAPPER, os.X_OK):
        return [WRAPPER, dev] + ([typ] if typ else [])
    sc = smartctl_path()
    return [sc, '-x', '-j'] + (['-d', typ] if typ else []) + [dev]


def list_disks():
    """[(geraet, transport)] ohne Root-Rechte."""
    out = subprocess.run(['lsblk', '-dnP', '-o', 'NAME,TYPE,TRAN'], capture_output=True, text=True).stdout
    res = []
    for line in out.splitlines():
        kv = dict(re.findall(r'(\w+)="(.*?)"', line))
        name = kv.get('NAME', '')
        if kv.get('TYPE') != 'disk' or re.match(r'(loop|zram|ram|sr|md|dm-|nbd)', name):
            continue
        m = re.match(r'(nvme\d+)n\d+$', name)
        dev = '/dev/' + (m.group(1) if m else name)
        res.append((dev, kv.get('TRAN', '')))
    res.sort(key=lambda x: (not x[0].startswith('/dev/nvme'), x[0]))
    return res


def disk_info(dev):
    """Stammdaten eines Geraets aus lsblk (ohne Root): vendor, model, serial, rev, size (Bytes), removable."""
    try:
        out = subprocess.run(['lsblk', '-dnbP', '-o', 'VENDOR,MODEL,SERIAL,REV,SIZE,RM', dev],
                             capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return {}
    kv = dict(re.findall(r'(\w+)="(.*?)"', out.splitlines()[0] if out.strip() else ''))
    try:
        size = int(kv.get('SIZE') or 0)
    except ValueError:
        size = 0
    return {'vendor': kv.get('VENDOR', '').strip(), 'model': kv.get('MODEL', '').strip(),
            'serial': kv.get('SERIAL', '').strip(), 'rev': kv.get('REV', '').strip(),
            'size': size, 'removable': kv.get('RM') == '1'}


def _valid(j):
    sc = j.get('smartctl', {})
    if sc.get('exit_status', 0) & 3:
        return False
    return bool(j.get('model_name')) and any(
        k in j for k in ('ata_smart_attributes', 'nvme_smart_health_information_log', 'ata_smart_data'))


def probe(runner, dev, tran, log):
    types = USB_TYPES if tran == 'usb' else ['']
    for t in types:
        try:
            rc, out, err = runner.run(probe_argv(dev, t), timeout=90)
            j = json.loads(out) if out.strip().startswith('{') else {}
        except Exception as e:
            log(f'{dev} [{t or "auto"}]: ' + _('Fehler {e}').format(e=e))
            continue
        if _valid(j):
            log(f'{dev}: ' + _('erkannt mit Typ "{t}" ({m})').format(t=t or 'auto', m=j.get('model_name')))
            j['_tran'] = tran
            j['_typ'] = t or j.get('device', {}).get('type', '')
            return j
        msgs = [m.get('string', '') for m in j.get('smartctl', {}).get('messages', [])]
        log(f'{dev} [{t or "auto"}]: ' + _('unbrauchbar') + f' {msgs[:1] or (err.strip()[:100] if err else "")}')
    return None


def fetch(runner, log):
    disks = list_disks()
    log(_('Laufwerke (lsblk): ') + ', '.join(f'{d}({t or "-"})' for d, t in disks))
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(lambda x: probe(runner, x[0], x[1], log), disks))
    out = []
    for (d, tran), j in zip(disks, res):
        if not j:
            # Geraet ohne S.M.A.R.T. (typisch USB-Stick, Speicherkarte): nur mit Stammdaten auffuehren;
            # leere Kartenleser (Groesse 0) bleiben weg.
            info = disk_info(d)
            if not info.get('size'):
                continue
            log(f'{d}: ' + _('keine S.M.A.R.T.-Werte, wird mit Stammdaten aufgeführt'))
            j = {'_nosmart': True, '_tran': tran, '_info': info}
        out.append((d, j))
    return out


# --------------------------------------------------------------------------
def _g(j, *path, default=None):
    for p in path:
        if isinstance(j, dict) and p in j:
            j = j[p]
        elif isinstance(j, list) and isinstance(p, int) and p < len(j):
            j = j[p]
        else:
            return default
    return j


def _yn(v):
    return 'Supported' if v else 'Not supported'


def _days(hours):
    return f'{hours // 24} days, {hours % 24} hours'


def _word(p):
    return ('Excellent' if p >= 90 else 'Good' if p >= 70 else 'Fair' if p >= 50
            else 'Poor' if p >= 30 else 'Critical')


WEAR_ATTRS = {231: 'SSD Life Left', 233: 'Media Wearout Indicator', 177: 'Wear Leveling Count',
              202: 'Percent Lifetime Remain', 169: 'Remaining Lifetime Perc', 232: 'Available Reserved Space',
              173: 'Average Erase Count', 245: 'SSD Life Left'}


def _attr_map(j):
    return {a['id']: a for a in _g(j, 'ata_smart_attributes', 'table', default=[])}


BACKUP = 'Wichtige Daten jetzt sichern. '
ADVICE = {
    5: BACKUP + 'Das Laufwerk hat defekte Speicherbereiche durch Reserve ersetzt. Wert beobachten: Bleibt er '
       'stabil, ist das tragbar; steigt er weiter, Laufwerk austauschen.',
    196: BACKUP + 'Häufige Neuzuordnungen defekter Sektoren. Wert beobachten, bei Anstieg austauschen.',
    197: BACKUP + 'Instabile Sektoren warten auf Neuzuordnung. Kommt der Wert nicht von selbst auf 0 zurück oder '
         'steigt er, Laufwerk zeitnah austauschen.',
    198: BACKUP + 'Beim Offline-Scan wurden nicht korrigierbare Sektoren gefunden. Austausch einplanen.',
    184: BACKUP + 'Fehler im internen Datenpfad (Cache/Controller). Laufwerk austauschen.',
    187: 'Lesefehler, die das Laufwerk nicht korrigieren konnte, wurden gemeldet. Wichtige Daten sichern und den '
         'Wert beobachten (in einigen Tagen erneut vergleichen). Bei manchen Herstellern steigt er auch nach '
         'unsauberem Abstecken oder Stromausfall; entscheidend ist, ob er weiter wächst. Dann Laufwerk '
         'austauschen. Bei USB-Betrieb auch Kabel/Adapter prüfen.',
    199: 'Übertragungsfehler zwischen Laufwerk und Anschluss, meist Kabel, Stecker oder USB-Adapter und nicht '
         'die Platte selbst. Anderes Kabel oder anderen Anschluss testen. Der Zähler sinkt nicht, sollte aber '
         'nach der Korrektur nicht weiter steigen.',
    'wear': BACKUP + 'Ein Verschleiß-/Reserve-Wert hat seine Schwelle erreicht. Laufwerk zeitnah ersetzen.',
    'critical_warning': BACKUP + 'Der Controller meldet eine Warnung (Bits: 1 Reserve niedrig, 2 Temperatur, '
                        '3 Zuverlässigkeit, 4 schreibgeschützt, 5 Pufferspeicher). Laufwerk austauschen oder '
                        'Hersteller-Tool prüfen.',
    'media': BACKUP + 'Der Controller hat Datenintegritätsfehler festgestellt. Laufwerk austauschen.',
    'errlog': 'Einträge im Fehlerprotokoll sind bei NVMe oft harmlos (z. B. ungültige Befehle). Nur kritisch, '
              'wenn gleichzeitig Media Errors oder Warnungen auftreten. Details: nvme error-log /dev/nvmeX.',
    'temptime': 'Das Laufwerk war über der Warnschwelle. Kühlung prüfen (Luftstrom, Kühlkörper, Thermal-Pad) '
                'und Temperatur im Reiter „Temperatur“ beobachten.',
    'ataerr': 'Das Laufwerk hat Fehler protokolliert. Details: smartctl -l error /dev/sdX. Alte Einträge sind '
              'meist harmlos; bei neuen Einträgen Daten sichern und Laufwerk beobachten.',
    'failed': BACKUP + 'Das Laufwerk meldet selbst, dass es ausfällt. Sofort sichern und ersetzen.',
}


def _note(finding, key):
    a = ADVICE.get(key)
    if a and i18n.LANG == 'en':
        a = i18n.EN_ADVICE.get(key, a)
    return f'{finding}{_(" – Empfehlung: ")}{a}' if a else finding


def assess(j):
    """-> (health, performance, grundlage, ist_ssd, restlebensdauer_prozent oder None)"""
    nvme = _g(j, 'nvme_smart_health_information_log')
    basis, life, notes = [], None, []
    if nvme is not None:
        pu = nvme.get('percentage_used', 0)
        health = 100 - min(100, pu)
        basis += ['Available Spare (Percent)', 'Percentage Used']
        sp, th = nvme.get('available_spare', 100), nvme.get('available_spare_threshold', 10)
        if sp < th:
            health = min(health, 20)
        if nvme.get('critical_warning', 0):
            health = min(health, 20)
            notes.append(_note('Critical Warning: ' + _('{x} (fließt in die Bewertung ein)').format(x=nvme['critical_warning']),
                               'critical_warning'))
        if nvme.get('media_errors', 0):
            health = min(health, 80)
            basis.append('Media and Data Integrity Errors')
            notes.append(_note('Media and Data Integrity Errors: '
                               + _('{x} (fließt in die Bewertung ein)').format(x=nvme['media_errors']), 'media'))
        for key, nm, ak in (('num_err_log_entries', 'Number of Error Information Log Entries', 'errlog'),
                            ('warning_temp_time', 'Warning Composite Temperature Time (minutes)', 'temptime'),
                            ('critical_comp_time', 'Critical Composite Temperature Time (minutes)', 'temptime')):
            if nvme.get(key, 0):
                notes.append(_note(f'{nm}: {nvme[key]}', ak))
        life = health
        ssd = True
        perf = 100
    else:
        at = _attr_map(j)
        ssd = _g(j, 'rotation_rate') == 0
        health = 100
        for aid, nm in WEAR_ATTRS.items():
            if aid in at and ssd:
                health = min(health, at[aid]['value'])
                life = at[aid]['value']
                basis.append(f'#{aid} {nm}')
                break
        raw = lambda i: (at[i]['raw']['value'] & 0xFFFFFFFF) if i in at else 0
        # (Attribut, Name, Staffel [(ab Rohwert, Abzug)])  -- schwere Fehler
        severe = ((5, 'Reallocated Sector Count', [(1, 5), (10, 15), (100, 30)]),
                  (197, 'Current Pending Sector Count', [(1, 20), (10, 30), (100, 45)]),
                  (198, 'Offline Uncorrectable', [(1, 20), (10, 30), (100, 45)]),
                  (184, 'End-to-End Error', [(1, 20)]),
                  (196, 'Reallocation Event Count', [(10, 5), (100, 15)]))
        # leichtere Auffaelligkeiten
        mild = ((187, 'Reported Uncorrectable Errors', [(1, 2), (10, 5), (100, 15)]),
                (199, 'UDMA CRC Error Count', [(100, 5)]))
        for group in (severe, mild):
            for aid, nm, tiers in group:
                r = raw(aid)
                if not r:
                    continue
                pen = 0
                for lim, p_ in tiers:
                    if r >= lim:
                        pen = p_
                if pen:
                    health -= pen
                    basis.append(f'#{aid} {nm}')
                    notes.append(_note(f'#{aid} {nm}: ' + _('Rohwert {r} (fließt in die Bewertung ein)').format(r=r), aid))
                else:
                    notes.append(_note(f'#{aid} {nm}: ' + _('Rohwert {r}').format(r=r), aid))
        for a in at.values():
            if a.get('thresh', 0) > 0 and a['value'] <= a['thresh']:
                health = min(health, 10)
                basis.append(f'#{a["id"]} {a["name"].replace("_", " ")}')
                notes.append(_note(f'#{a["id"]} {a["name"].replace("_", " ")}: '
                                   + _('Wert {v} unter/gleich Schwelle {t} (fließt in die Bewertung ein)')
                                   .format(v=a['value'], t=a['thresh']), 'wear'))
        perf = 100
        for aid in (2, 8, 3):
            if aid in at and not ssd:
                perf = min(perf, at[aid]['value'])
        if not basis:
            basis = ['Reallocated Sector Count', 'Pending Sectors'] if not ssd else ['S.M.A.R.T. Attribute']
    if nvme is None:
        n_err = _g(j, 'ata_smart_error_log', 'summary', 'count', default=0)
        if n_err:
            notes.append(_note(_('ATA-Fehlerprotokoll enthält {n} Eintrag/Einträge').format(n=n_err), 'ataerr'))
    if _g(j, 'smart_status', 'passed') is False:
        notes.append(_note(_('S.M.A.R.T.-Gesamtstatus des Laufwerks: FAILED'), 'failed'))
        health = min(health, 5)
        basis.append(_('S.M.A.R.T. Gesamtstatus FAILED'))
    return max(0, min(100, int(health))), max(0, min(100, int(perf))), basis, ssd, life, notes


def _summary_text(health, ssd, basis, notes=()):
    w = _word(health)
    obj = _('Der Zustand der SSD ist') if ssd else _('Der Zustand des Laufwerks ist')
    first = _({'Excellent': 'PERFEKT. Es wurden keine problematischen oder schwachen Sektoren gefunden.',
               'Good': 'GUT. Es gibt leichte Auffälligkeiten, aber keine unmittelbare Gefahr.',
               'Fair': 'MÄSSIG. Es treten Probleme auf, die beobachtet werden sollten.',
               'Poor': 'SCHLECHT. Es besteht erhöhte Ausfallgefahr.',
               'Critical': 'KRITISCH. Es droht ein Ausfall.'}[w])
    act = _({'Excellent': 'Keine Maßnahmen erforderlich.', 'Good': 'Keine Maßnahmen erforderlich.',
             'Fair': 'Maßnahme: Daten regelmäßig sichern und das Laufwerk beobachten.',
             'Poor': 'Maßnahme: Daten umgehend sichern, Ersatz einplanen.',
             'Critical': 'Maßnahme: Daten sofort sichern und das Laufwerk ersetzen.'}[w])
    if notes and w in ('Excellent', 'Good'):
        act = _('Maßnahme: Keine dringende Maßnahme nötig, bitte aber die zusätzlichen Hinweise beachten.')
    return [f'{obj} {first}',
            _('Gesundheit und Leistung wurden auf Basis der ausgelesenen Werte berechnet (smartctl-Backend): ')
            + ', '.join(basis),
            ] + ([f'{_("Hinweis:")} {n}' for n in notes]) + [act]


def _kv(key, val):
    leader = ' ' + '. ' * max(1, (46 - len(key)) // 2)
    return f'    {key}{leader}: {val}\n'


def _sect(title, items):
    items = [(k, v) for k, v in items if v not in (None, '')]
    if not items:
        return ''
    s = f'   {title}\n   {"-" * len(title)}\n'
    for k, v in items:
        s += _kv(k, v)
    return s + '\n'


FLAGS = [('prefailure', 'Pre-Failure'), ('updated_online', 'Online'), ('performance', 'Performance'),
         ('error_rate', 'Error-Rate'), ('event_count', 'Event Count'), ('auto_keep', 'Self Preserving')]


def _smart_table(j):
    nvme = _g(j, 'nvme_smart_health_information_log')
    if nvme is not None:
        names = [('critical_warning', 'Critical Warning'), ('temperature', 'Composite Temperature (Celsius)'),
                 ('available_spare', 'Available Spare (Percent)'),
                 ('available_spare_threshold', 'Available Spare Threshold'),
                 ('percentage_used', 'Percentage Used'),
                 ('data_units_read', 'Data Units Read (512000 Bytes)'),
                 ('data_units_written', 'Data Units Written (512000 Bytes)'),
                 ('host_reads', 'Host Read Commands'), ('host_writes', 'Host Write Commands'),
                 ('controller_busy_time', 'Controller Busy Time (minutes)'), ('power_cycles', 'Power Cycles'),
                 ('power_on_hours', 'Power On Hours'), ('unsafe_shutdowns', 'Unsafe Shutdowns'),
                 ('media_errors', 'Media and Data Integrity Errors'),
                 ('num_err_log_entries', 'Number of Error Information Log Entries'),
                 ('warning_temp_time', 'Warning Composite Temperature Time (minutes)'),
                 ('critical_comp_time', 'Critical Composite Temperature Time (minutes)')]
        s = f'{"Attribute":<62}{"Threshold":<12}{"Value":>16}\n'
        for k, n in names:
            if k in nvme:
                s += f'{n:<62}{"":<12}{nvme[k]:>16,}\n'
        for i, t in enumerate(nvme.get('temperature_sensors', []), 1):
            if t is None:
                continue
            s += f'{"Temperature Sensor " + str(i):<62}{"":<12}{t:>16,}\n'
        return s
    tbl = _g(j, 'ata_smart_attributes', 'table')
    if not tbl:
        return ''
    s = (f'{"No.":<5}{"Attribute":<27}{"Thre..":<7}{"Value":<7}{"Worst":<7}{"Data":<20}'
         f'{"Status":<24}{"Flags"}\n')
    for a in tbl:
        wf = a.get('when_failed', '')
        st = 'FAILED NOW' if wf == 'now' else 'FAILED (past)' if wf == 'past' else (
            'OK (Always passing)' if a.get('thresh', 0) == 0 else 'OK')
        fl = ', '.join(lbl for key, lbl in FLAGS if _g(a, 'flags', key))
        name = a['name'].replace('_', ' ')
        name = name if len(name) <= 24 else name[:22] + '..'
        data = f'{a["raw"]["value"]:012X}'
        s += (f'{a["id"]:<5}{name:<27}{a.get("thresh", 0):<7}{a["value"]:<7}{a["worst"]:<7}'
              f'{data:<20}{st:<24}{fl}\n')
    return s


def nosmart_block(num, dev, j):
    """Block fuer ein Geraet ohne S.M.A.R.T.: nur Stammdaten, bewusst ohne Gesundheits-/Leistungswert."""
    i = j.get('_info', {})
    model = ' '.join(x for x in (i.get('vendor'), i.get('model')) if x) or _('Unbekanntes Gerät')
    tran = j.get('_tran', '')
    iface = tran.upper() if tran else ('SD/MMC' if dev.startswith('/dev/mmc') else '?')
    size = i.get('size', 0)
    s = f'  -- Physical Disk Information - Disk: #{num}: {model} --\n\n'
    s += '   Hard Disk Summary\n   -------------------\n'
    for k, v in (('Hard Disk Number', num), ('Hard Disk Device', dev), ('Interface', iface),
                 ('Hard Disk Model ID', model), ('Firmware Revision', i.get('rev')),
                 ('Hard Disk Serial Number', i.get('serial')),
                 ('Total Size', f'{size // MIB} MB' if size else None),
                 ('Removable Media', 'Yes' if i.get('removable') else None),
                 ('S.M.A.R.T. Support', 'Not available')):
        if v not in (None, ''):
            s += _kv(k, v)
    s += '\n'
    for ln in (_('Dieses Gerät meldet keine S.M.A.R.T.-Werte (typisch für USB-Sticks und Speicherkarten). '
                 'Eine Gesundheitsbewertung ist deshalb nicht möglich.'),
               _('Ein „OK“ des Controllers sagt bei solchen Geräten nichts über die Flash-Zellen aus. '
                 'Mit dem Lesetest unten kann das Gerät einmal komplett gelesen werden (nur lesend).')):
        s += f'    {ln}\n'
    return s + '\n'


def disk_block(num, dev, j):
    if j.get('_nosmart'):
        return nosmart_block(num, dev, j)
    nvme = _g(j, 'nvme_smart_health_information_log')
    model = j.get('model_name', '?')
    health, perf, basis, ssd, life, notes = assess(j)
    cap = _g(j, 'user_capacity', 'bytes') or _g(j, 'nvme_total_capacity') or 0
    tran = j.get('_tran', '')
    if nvme is not None:
        iface = 'NVMe' if tran != 'usb' else f'USB-NVMe ({j.get("_typ", "")})'
    else:
        spd = _g(j, 'interface_speed', 'current', 'string') or _g(j, 'interface_speed', 'max', 'string') or ''
        iface = (f'S-ATA {spd}' if tran != 'usb' else f'USB / ATA ({j.get("_typ", "")}) {spd}').strip()
    poh = _g(j, 'power_on_time', 'hours', default=0)
    temp = _g(j, 'temperature', 'current')
    tmax = _g(j, 'temperature', 'lifetime_max', default=temp)
    if not tmax or (temp is not None and tmax < temp):
        tmax = temp
    hdr = f'  -- Physical Disk Information - Disk: #{num}: {model} --\n\n'
    sm = [('Hard Disk Number', num), ('Hard Disk Device', dev), ('Interface', iface),
          ('Hard Disk Model ID', model), ('Firmware Revision', j.get('firmware_version')),
          ('Hard Disk Serial Number', j.get('serial_number')),
          ('Total Size', f'{cap // MIB} MB' if cap else None),
          ('Current Temperature', f'{temp} °C ({round(temp * 1.8 + 32)} °F)' if temp is not None else '?'),
          ('Maximum Temperature (during Entire Lifespan)',
           f'{tmax} °C ({round(tmax * 1.8 + 32)} °F)' if tmax is not None else None),
          ('Power On Time', _days(poh) if poh else None)]
    if life is not None and poh:
        used = 100 - life
        days = 1001 if used <= 0 else (poh * life / used) / 24
        sm.append(('Estimated Remaining Lifetime',
                   'more than 1000 days' if days > 1000 else f'{int(days)} days'))
    writes = None
    if nvme is not None:
        writes = nvme.get('data_units_written', 0) * 512000
    else:
        at = _attr_map(j)
        lbs = j.get('logical_block_size', 512)
        for aid, f in ((241, lambda a: a['raw']['value'] * lbs if 'LBA' in a['name'] else
                        a['raw']['value'] * 2 ** 30 if 'GiB' in a['name'] else
                        a['raw']['value'] * 32 * MIB if '32MiB' in a['name'] else None),
                       (246, lambda a: a['raw']['value'] * lbs if 'LBA' in a['name'] else None)):
            if aid in at:
                writes = f(at[aid])
                if writes:
                    break
    if writes:
        sm.append(('Lifetime Writes', f'{writes / 2 ** 40:.2f} TB'))
    sm.append(('Health', f'{"#" * round(health / 5):-<20} {health} % ({_word(health)})'))
    sm.append(('Performance', f'{"#" * round(perf / 5):-<20} {perf} % ({_word(perf)})'))
    s = hdr + '   Hard Disk Summary\n   -------------------\n'
    for k, v in sm:
        if v not in (None, ''):
            s += _kv(k, v)
    s += '\n'
    for ln in _summary_text(health, ssd, basis, notes):
        s += f'    {ln}\n'
    s += '\n'

    # ---- Detailabschnitte
    if nvme is not None:
        ns = _g(j, 'nvme_namespaces', 0, default={})
        s += _sect('Properties', [
            ('NVMe Standard Version', _g(j, 'nvme_version', 'string')),
            ('PCI Vendor ID (VID)', f'0x{_g(j, "nvme_pci_vendor", "id", default=0):04X}'
             if _g(j, 'nvme_pci_vendor', 'id') is not None else None),
            ('IEEE OUI Identifier', _g(j, 'nvme_ieee_oui_identifier')),
            ('Controller ID', _g(j, 'nvme_controller_id')),
            ('Number Of Namespaces', _g(j, 'nvme_number_of_namespaces')),
            ('Total Capacity (bytes)', _g(j, 'nvme_total_capacity')),
            ('Unallocated Capacity (bytes)', _g(j, 'nvme_unallocated_capacity')),
            (_('S.M.A.R.T. Gesamtstatus'), 'PASSED' if _g(j, 'smart_status', 'passed') else 'FAILED')])
        s += _sect('NVMe Namespace Information', [
            ('NS 1 Total Sectors', _g(ns, 'size', 'blocks')),
            ('NS 1 Sector Size', f'{_g(ns, "formatted_lba_size")} bytes' if _g(ns, 'formatted_lba_size') else None),
            ('NS 1 Capacity (bytes)', _g(ns, 'capacity', 'bytes'))])
    else:
        rot = _g(j, 'rotation_rate')
        s += _sect('ATA Information', [
            ('Model Family', j.get('model_family')),
            ('ATA Revision', _g(j, 'ata_version', 'string')),
            ('Transport Version', _g(j, 'sata_version', 'string')),
            ('Total Sectors', _g(j, 'user_capacity', 'blocks')),
            ('Logical Sector Size', _g(j, 'logical_block_size')),
            ('Physical Sector Size', _g(j, 'physical_block_size')),
            ('Highest Possible Transfer Rate', _g(j, 'interface_speed', 'max', 'string')),
            ('Negotiated Transfer Rate', _g(j, 'interface_speed', 'current', 'string')),
            ('Form Factor', _g(j, 'form_factor', 'name')),
            ('Nominal Media Rotation Rate', None if rot is None else
             ('Non-rotating Media (SSD)' if rot == 0 else f'{rot} rpm'))])
        s += _sect('ATA Features', [
            ('S.M.A.R.T.', _yn(_g(j, 'smart_support', 'available')) +
             (', Enabled' if _g(j, 'smart_support', 'enabled') else ', Disabled')),
            ('Write Cache', None if _g(j, 'write_cache') is None else
             'Supported, ' + ('Enabled' if _g(j, 'write_cache', 'enabled') else 'Disabled')),
            ('Read Look-Ahead', None if _g(j, 'read_lookahead') is None else
             'Supported, ' + ('Enabled' if _g(j, 'read_lookahead', 'enabled') else 'Disabled')),
            ('Advanced Power Management', None if _g(j, 'ata_apm') is None else
             ('Enabled' if _g(j, 'ata_apm', 'enabled') else 'Disabled')),
            ('Acoustic Management', None if _g(j, 'ata_aam') is None else
             ('Enabled' if _g(j, 'ata_aam', 'enabled') else 'Disabled')),
            ('Security', _g(j, 'ata_security', 'string')),
            ('TRIM Command', None if _g(j, 'trim') is None else _yn(_g(j, 'trim', 'supported')))])
        d = _g(j, 'ata_smart_data', default={})
        st = _g(d, 'capabilities', default={})
        s += _sect('S.M.A.R.T. Details', [
            ('Overall Health Self-assessment', 'PASSED' if _g(j, 'smart_status', 'passed') else 'FAILED'),
            ('Off-line Data Collection Status', _g(d, 'offline_data_collection', 'status', 'string')),
            ('Self Test Execution Status', _g(d, 'self_test', 'status', 'string')),
            ('Short Self-test', _yn(st.get('self_tests_supported'))),
            ('Short Self-test Estimated Time', f'{_g(d, "self_test", "polling_minutes", "short")} minutes'
             if _g(d, 'self_test', 'polling_minutes', 'short') else None),
            ('Extended Self-test Estimated Time', f'{_g(d, "self_test", "polling_minutes", "extended")} minutes'
             if _g(d, 'self_test', 'polling_minutes', 'extended') else None),
            ('Error Log Entries', _g(j, 'ata_smart_error_log', 'summary', 'count')),
            ('Self-test Log Entries', _g(j, 'ata_smart_self_test_log', 'standard', 'count'))])
        stats = []
        for pg in _g(j, 'ata_device_statistics', 'pages', default=[]) or []:
            if not pg:
                continue
            for e in pg.get('table', []):
                if 'value' in e and e.get('name'):
                    stats.append((e['name'], f'{e["value"]:,}'))
        s += _sect('Device Statistics', stats)
    s += '   S.M.A.R.T.\n   ------------\n' + _smart_table(j) + '\n\n'
    return s


def partitions():
    rows, seen = [], set()
    try:
        with open('/proc/mounts') as f:
            mounts = [l.split() for l in f]
    except OSError:
        return ''
    for m in mounts:
        src, mp, fs = m[0], m[1].replace('\\040', ' '), m[2]
        if not src.startswith('/dev/') or src in seen or src.startswith('/dev/loop'):
            continue
        seen.add(src)
        try:
            st = os.statvfs(mp)
        except OSError:
            continue
        tot, free = st.f_blocks * st.f_frsize // MIB, st.f_bavail * st.f_frsize // MIB
        rows.append((mp, tot, free, src, st.f_bsize, st.f_files, fs))
    if not rows:
        return ''
    s = '  -- Partition Information --\n\n'
    s += (f'{"Logical Drive":<40}{"Total Space":<20}{"Free Space":<20}{"Free Space %":<15}'
          f'{"Used Space":<22}{"Disk":<20}{"Block Size":<12}{"Files":<13}{"File System"}\n')
    for mp, tot, free, src, bs, nf, fs in rows:
        pct = int(100 * free / tot) if tot else 0
        bar = '#' * round((100 - pct) / 5)
        s += (f'{mp[:38]:<40}{f"{tot:,} MB":<20}{f"{free:,} MB":<20}{f"{pct} %":<15}'
              f'{bar + "-" * (20 - len(bar)):<22}{src[:18]:<20}{bs:<12}{nf:<13}{fs}\n')
    return s


def build_report(results):
    sc = next((_g(j, 'smartctl', 'version', default=[]) for _d, j in results if not j.get('_nosmart')), [])
    s = '  -- General Information --\n\n   Application Information\n   -------------------------\n'
    s += _kv('Installed Version', 'smartctl' + (' ' + '.'.join(map(str, sc)) if sc else '') + _(' (eigene Auswertung)'))
    s += _kv('Current Date And Time', time.strftime('%d-%m-%y %H:%M:%S'))
    s += '\n   Computer Information\n   ----------------------\n'
    s += _kv('Computer Name', socket.gethostname())
    s += '\n   System Information\n   --------------------\n'
    s += _kv('OS Version', 'Linux : ' + os.uname().release) + '\n\n'
    for i, (dev, j) in enumerate(results):
        s += disk_block(i, dev, j)
    s += partitions()
    return s
