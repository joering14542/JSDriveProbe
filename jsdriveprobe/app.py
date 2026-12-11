#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""JSDriveProbe - grafische Oberflaeche zur Laufwerksueberwachung (S.M.A.R.T.).
Datenquellen: smartctl (eigene Auswertung) oder die Linux-Konsolenversion von
Hard Disk Sentinel.  Benoetigt Python 3, GTK 4 (PyGObject), pycairo.

Das Programm laeuft als normaler Benutzer und ruft die Werkzeuge per sudo auf
(das Passwort wird einmalig abgefragt und nur im Arbeitsspeicher gehalten).
Inoffiziell: nicht mit H.D.S. Hungary verbunden.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdsinstall  # noqa: E402
import readtest  # noqa: E402
import hdsparse  # noqa: E402
import i18n  # noqa: E402
import smartbackend  # noqa: E402
from i18n import _  # noqa: E402

import meta  # noqa: E402

APP_ID = meta.APP_ID
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONF_DIR = os.path.join(GLib.get_user_config_dir(), 'jsdriveprobe')
DATA_DIR = os.path.join(GLib.get_user_data_dir(), 'jsdriveprobe')
CONF_FILE = os.path.join(CONF_DIR, 'settings.json')
_OLD = (os.path.join(GLib.get_user_config_dir(), 'hdsentinel-gui'), os.path.join(GLib.get_user_data_dir(), 'hdsentinel-gui'))
HIST_FILE = os.path.join(DATA_DIR, 'history.json')


def _migrate():
    """Einstellungen/Verlauf der Vorversion (hdsentinel-gui) uebernehmen."""
    import shutil
    for old, new, name in ((_OLD[0], CONF_DIR, 'settings.json'), (_OLD[1], DATA_DIR, 'history.json')):
        src, dst = os.path.join(old, name), os.path.join(new, name)
        if os.path.isfile(src) and not os.path.exists(dst):
            try:
                os.makedirs(new, exist_ok=True)
                shutil.copy2(src, dst)
            except OSError:
                pass

DEFAULTS = {
    'binary': '',            # leer = im PATH bzw. in /usr/local/sbin, /opt/hdsentinel suchen
    'dev_mode': 'default',   # default | dev | devs | onlydevs | nodevs
    'dev_list': '',
    'interval': 0,           # Sekunden, 0 = aus
    'backend': 'hdsentinel', # hdsentinel | smartctl
    'lang': 'de',            # de | en
    'hds_hint_shown': False,
}

CSS = b"""
.statusbox { padding: 8px; border: 1px solid #888; color: #000; }
.st-good { background: #b7ffb7; }
.st-warn { background: #fff3a0; }
.st-bad  { background: #ffb4b4; }
.st-unknown { background: #e4e4e4; }
progressbar.horizontal trough, progressbar.horizontal progress { min-height: 22px; border-radius: 0; }
progressbar.horizontal text { font-size: 0; }
progressbar.horizontal trough { background: #d9d9d9; }
.bartext { font-weight: bold; font-size: 11px; color: #000; }
progressbar.good progress { background: #4fd24f; background-image: none; }
progressbar.warn progress { background: #f0cf2e; background-image: none; }
progressbar.bad  progress { background: #e5534b; background-image: none; }
progressbar.unknown progress { background: #aaa; background-image: none; }
progressbar.space progress { background: #c026d3; background-image: none; }
progressbar text { font-weight: bold; color: #000; }
.diskrow { padding: 4px 6px; border-bottom: 1px solid #c8c8c8; }
.sect { font-weight: bold; background: #e6e6e6; padding: 3px 6px; }
.big { font-weight: bold; }
.hintbox { background: #ffcc80; color: #000; border: 2px solid #e65100; padding: 8px; font-weight: bold; }
.warnhint { color: #b45309; font-weight: bold; }
.warnmark { background: #ffd54f; color: #000; font-weight: bold; padding: 0 6px; }
.dim { color: #777; }
"""

COLORS = {'good': '#4fd24f', 'warn': '#f0cf2e', 'bad': '#e5534b', 'unknown': '#aaaaaa'}


def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, path)


def temp_level(t):
    if t is None:
        return 'unknown'
    return 'good' if t < 50 else ('warn' if t < 60 else 'bad')


def fmt_gb(mb):
    gb = mb / 1024.0
    return f'{gb / 1024:.2f} TB' if gb >= 1024 else f'{gb:.1f} GB'


class Bar(Gtk.Overlay):
    """Fortschrittsbalken mit mittig eingeblendetem Text."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.pb = Gtk.ProgressBar()
        self.lbl = Gtk.Label()
        self.lbl.add_css_class('bartext')
        self.lbl.set_can_target(False)
        self.set_child(self.pb)
        self.add_overlay(self.lbl)

    def set_fraction(self, f):
        self.pb.set_fraction(max(0.0, min(1.0, f)))

    def set_text(self, t):
        self.lbl.set_text(t)

    def set_show_text(self, _):
        pass

    def add_css_class(self, c):
        self.pb.add_css_class(c)

    def remove_css_class(self, c):
        self.pb.remove_css_class(c)


# --------------------------------------------------------------------------
# Programmaufruf mit sudo
# --------------------------------------------------------------------------
class Runner:
    def __init__(self):
        self.password = None

    def binary(self, conf):
        cands = []
        user = (conf.get('binary') or '').strip().strip('"\'')
        if user:
            user = os.path.expandvars(os.path.expanduser(user))
            if os.path.isdir(user):  # Ordner angegeben: HDSentinel darin suchen
                cands += [os.path.join(user, 'HDSentinel'), os.path.join(user, 'hdsentinel')]
            else:
                cands.append(user)
        dirs = os.environ.get('PATH', '').split(os.pathsep) + ['/usr/local/sbin', '/usr/local/bin',
                                                               '/opt/hdsentinel', '/opt/HDSentinel']
        for p in dirs:
            cands.append(os.path.join(p, 'HDSentinel'))
            cands.append(os.path.join(p, 'hdsentinel'))
        for c in cands:
            if c and os.path.isfile(c):
                if not os.access(c, os.X_OK):
                    try:  # heruntergeladene Datei ohne Ausfuehrungsrecht
                        os.chmod(c, os.stat(c).st_mode | 0o111)
                    except OSError:
                        continue
                if os.access(c, os.X_OK):
                    return c
        return None

    def needs_password(self, argv=None):
        """True, wenn sudo fuer genau diesen Aufruf ein Passwort verlangt.

        sudo -l allein taugt nicht: Sobald irgendeine NOPASSWD-Regel existiert (z.B. fuer den Helfer),
        meldet es Erfolg ohne Passwort. Die ausfuehrliche Ausgabe (-ll) nennt dagegen fuer die
        tatsaechlich passende Regel '!authenticate', wenn kein Passwort noetig ist."""
        if os.geteuid() == 0:
            return False
        try:
            env = dict(os.environ, LC_ALL='C')
            r = subprocess.run(['sudo', '-n', '-ll'] + list(argv or []), capture_output=True, timeout=10, env=env)
            return not (r.returncode == 0 and b'!authenticate' in r.stdout)
        except Exception:
            return True

    def check_password(self, pw):
        try:
            r = subprocess.run(['sudo', '-S', '-p', '', '-v'], input=(pw + '\n').encode(),
                               capture_output=True, timeout=30)
            return r.returncode == 0
        except Exception:
            return False

    def prefix(self):
        if os.geteuid() == 0:
            return [], None
        if self.password is None:
            return ['sudo', '-n'], None
        return ['sudo', '-S', '-p', ''], (self.password + '\n').encode()

    def run(self, argv, timeout=180):
        pre, stdin = self.prefix()
        cwd = tempfile.mkdtemp(prefix='hdsgui-')
        try:
            r = subprocess.run(pre + argv, input=stdin, capture_output=True, timeout=timeout, cwd=cwd)
        finally:
            try:
                for f in os.listdir(cwd):
                    pass
                os.rmdir(cwd)
            except OSError:
                pass
        return r.returncode, hdsparse.decode(r.stdout), hdsparse.decode(r.stderr)


# --------------------------------------------------------------------------
# Diagramm (cairo)
# --------------------------------------------------------------------------
def draw_chart(cr, w, h, points, unit='', ymin=None, ymax=None, color=(0, 0, 0.8)):
    """points: [(timestamp, value)]"""
    cr.set_source_rgb(0.93, 0.93, 0.93)
    cr.rectangle(0, 0, w, h)
    cr.fill()
    L, R, T, B = 44, 16, 14, 34
    pw, ph = w - L - R, h - T - B
    if pw < 40 or ph < 30:
        return
    cr.set_source_rgb(1, 1, 1)
    cr.rectangle(L, T, pw, ph)
    cr.fill()
    cr.set_source_rgb(0.4, 0.4, 0.4)
    cr.set_line_width(1)
    cr.rectangle(L + .5, T + .5, pw, ph)
    cr.stroke()
    cr.select_font_face('Sans')
    cr.set_font_size(10)
    if not points:
        cr.move_to(L + 10, T + ph / 2)
        cr.show_text(_('Noch keine Messwerte - Aktualisieren / Auto-Aktualisierung nutzen'))
        return
    vals = [v for _, v in points]
    lo = min(vals) - 3 if ymin is None else ymin
    hi = max(vals) + 3 if ymax is None else ymax
    if hi - lo < 5:
        hi = lo + 5
    t0, t1 = points[0][0], points[-1][0]
    if t1 - t0 < 60:
        t1 = t0 + 60

    def X(t): return L + (t - t0) / (t1 - t0) * pw
    def Y(v): return T + ph - (v - lo) / (hi - lo) * ph

    cr.set_dash([2, 3])
    cr.set_line_width(1)
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        y = Y(v)
        cr.set_source_rgb(.7, .7, .7)
        cr.move_to(L, y)
        cr.line_to(L + pw, y)
        cr.stroke()
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(4, y + 3)
        cr.show_text(f'{v:.0f}')
    for i in range(6):
        t = t0 + (t1 - t0) * i / 5
        x = X(t)
        cr.set_source_rgb(.7, .7, .7)
        cr.move_to(x, T)
        cr.line_to(x, T + ph)
        cr.stroke()
        fmt = '%H:%M' if t1 - t0 < 86400 * 2 else '%d.%m. %H:%M'
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(max(0, x - 18), T + ph + 14)
        cr.show_text(time.strftime(fmt, time.localtime(t)))
    cr.set_dash([])
    cr.set_source_rgb(*color)
    cr.set_line_width(2)
    for i, (t, v) in enumerate(points):
        (cr.move_to if i == 0 else cr.line_to)(X(t), Y(v))
    cr.stroke()
    for t, v in points[-1:]:
        cr.arc(X(t), Y(v), 3.5, 0, 6.3)
        cr.fill()
        txt = f'{v:g}{unit}'
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(min(X(t) - 14, L + pw - 40), Y(v) - 8)
        cr.show_text(txt)


class Chart(Gtk.DrawingArea):
    def __init__(self, unit='', ymin=None, ymax=None, color=(0, 0, .8)):
        super().__init__()
        self.points, self.unit, self.ymin, self.ymax, self.color = [], unit, ymin, ymax, color
        self.set_content_height(200)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_draw_func(self._draw)

    def _draw(self, area, cr, w, h):
        draw_chart(cr, w, h, self.points, self.unit, self.ymin, self.ymax, self.color)

    def set_points(self, pts):
        self.points = pts
        self.queue_draw()


def draw_disk_icon(cr, w, h, kind, level):
    cr.translate(w / 2, h / 2)
    s = min(w, h) / 120.0
    cr.scale(s, s)
    # Gehaeuse
    cr.set_source_rgb(.62, .62, .64)
    cr.move_to(-50, -8)
    cr.line_to(-30, -42)
    cr.line_to(36, -42)
    cr.line_to(52, -8)
    cr.close_path()
    cr.fill()
    cr.set_source_rgb(.38, .38, .40)
    cr.rectangle(-52, -8, 104, 36)
    cr.fill()
    cr.set_source_rgb(.82, .82, .84)
    cr.select_font_face('Sans', 0, 1)
    size = 24
    cr.set_font_size(size)
    ext = cr.text_extents(kind)
    max_w = 68  # Breite der oberen Flaeche (Trapez) abzueglich Rand
    if ext.width > max_w:
        size = size * max_w / ext.width
        cr.set_font_size(size)
        ext = cr.text_extents(kind)
    # mittig auf der oberen Flaeche (y von -42 bis -8) platzieren
    cr.move_to(3 - ext.x_bearing - ext.width / 2, -25 - ext.y_bearing - ext.height / 2)
    cr.show_text(kind)
    # LED
    c = COLORS.get(level, COLORS['unknown'])
    cr.set_source_rgb(int(c[1:3], 16) / 255, int(c[3:5], 16) / 255, int(c[5:7], 16) / 255)
    cr.arc(36, 21, 4, 0, 6.3)
    cr.fill()


# --------------------------------------------------------------------------
# Hauptfenster
# --------------------------------------------------------------------------
class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app, offline_file=None, runner=None, skip_record=False):
        super().__init__(application=app, title=meta.NAME, icon_name='jsdriveprobe')
        self.set_default_size(1080, 720)
        self.conf = dict(DEFAULTS, **load_json(CONF_FILE, {}))
        i18n.set_lang(self.conf.get('lang', 'de'))
        self.hist = load_json(HIST_FILE, {})
        self.runner = runner or Runner()
        if self.conf.get('backend') == 'hdsentinel' and not self.runner.binary(self.conf):
            self.conf['backend'] = 'smartctl'   # HDSentinel ist optional; nicht gespeichert
        self._skip_record = skip_record
        self.disks, self.parts, self.general = [], [], {}
        self.sel = 0
        self.busy = False
        self.timer = None
        self.offline = offline_file
        self.last_raw = ''
        self.updated = None

        self.rt = {}                      # Geraet -> Zustand/Ergebnis des Lesetests
        self.rt_running = None
        self.rt_cancel = threading.Event()
        self.connect('close-request', lambda *a: (self.rt_cancel.set(), False)[1])
        self._actions()
        self._build()
        self.log(_('Programm gestartet.'))
        if os.environ.get('JSDP_SEL'):
            GLib.timeout_add(9000, lambda: self.disklist.select_row(self.disklist.get_row_at_index(int(os.environ['JSDP_SEL']))) and False)
        if os.environ.get('JSDP_TAB'):
            GLib.timeout_add(1500, lambda: self.nb.set_current_page(int(os.environ['JSDP_TAB'])) and False)
        self.apply_timer()
        self.update_hds_availability()
        if offline_file:
            GLib.idle_add(self.load_file, offline_file)
        else:
            GLib.idle_add(self.refresh)
            GLib.timeout_add(1200, self.first_run_hint)

    # ---------------- HDSentinel ist optional
    def hds_available(self):
        return bool(self.runner.binary(self.conf))

    def update_hds_availability(self):
        b = self.src_btn.get('hdsentinel')
        if b is None:
            return
        ok = self.hds_available()
        b.set_sensitive(ok)
        b.set_tooltip_text(_('Werte und Bewertung von HDSentinel') if ok else
                           _('HDSentinel ist nicht installiert (optional). Download: Hilfe → HDSentinel herunterladen'))

    def install_hds(self):
        """HDSentinel auf Wunsch von der Herstellerseite laden und fuer den Benutzer einrichten."""
        dest = os.path.join(DATA_DIR, 'hdsentinel')
        d = Gtk.AlertDialog()
        d.set_message(_('HDSentinel herunterladen und einrichten'))
        if not hdsinstall.arch():
            d.set_detail(_('Für diese Prozessorarchitektur gibt es keine automatische Einrichtung. '
                           'Bitte die passende Version von der Download-Seite laden.'))
            d.set_buttons([_('Zur Download-Seite'), _('Schließen')])
            d.set_cancel_button(1)
            d.choose(self, None, lambda dlg, res: self._hds_site_if(dlg, res, 0))
            return
        d.set_detail(_(i18n.key('JSDriveProbe lädt die Linux-Konsolenversion')).format(
            url=hdsinstall.PAGE, dest=dest))
        d.set_buttons([_('Herunterladen und einrichten'), _('Zur Download-Seite'), _('Abbrechen')])
        d.set_cancel_button(2)

        def done(dlg, res):
            try:
                n = dlg.choose_finish(res)
            except GLib.Error:
                return
            if n == 0:
                self._do_install_hds(dest)
            elif n == 1:
                self.open_hds_site()
        d.choose(self, None, done)

    def check_hds_update(self):
        """Auf Knopfdruck: fragt die Herstellerseite nach der neuesten Version (kein automatischer Abruf)."""
        installed = self.hds_version() if self.hds_available() else ''
        self.log(_('Suche nach neuerer HDSentinel-Version …'))

        def work():
            try:
                res = hdsinstall.latest()
                err = None
            except Exception as e:
                res = None
                err = str(e) or e.__class__.__name__
            GLib.idle_add(finished, res, err)

        def finished(res, err):
            if err:
                msg = (_('Für diese Prozessorarchitektur gibt es keine automatische Einrichtung.')
                       if err == 'unsupported-arch' else err)
                self.error(_('Update-Prüfung fehlgeschlagen'),
                           _(i18n.key('Die Herstellerseite konnte nicht ausgewertet')).format(err=msg, url=hdsinstall.PAGE))
                return False
            url, ver = res
            cur, new = hdsinstall.ver_key(installed), hdsinstall.ver_key(ver)
            if cur and new and new <= cur:
                self.error(_('HDSentinel ist aktuell'),
                           _('Installiert: {a}\nNeueste Version auf der Herstellerseite: {b}').format(a=installed, b=ver))
                return False
            d = Gtk.AlertDialog()
            d.set_message(_('Neuere HDSentinel-Version verfügbar'))
            d.set_detail(_(i18n.key('Installiert: {a}\nVerfügbar')).format(a=installed or '–', b=ver, url=url,
                                                                           dest=os.path.join(DATA_DIR, 'hdsentinel')))
            d.set_buttons([_('Herunterladen und einrichten'), _('Abbrechen')])
            d.set_cancel_button(1)

            def done(dlg, r):
                try:
                    if dlg.choose_finish(r) == 0:
                        self._do_install_hds(os.path.join(DATA_DIR, 'hdsentinel'))
                except GLib.Error:
                    pass
            d.choose(self, None, done)
            return False
        threading.Thread(target=work, daemon=True).start()

    def _hds_site_if(self, dlg, res, want):
        try:
            if dlg.choose_finish(res) == want:
                self.open_hds_site()
        except GLib.Error:
            pass

    def _do_install_hds(self, dest):
        self.log(_('HDSentinel wird heruntergeladen …'))
        self.set_title(meta.NAME + ' – ' + _('HDSentinel wird heruntergeladen …'))

        def work():
            try:
                path, url = hdsinstall.install(dest)
                err = None
            except Exception as e:  # Netzwerk-, ZIP- oder Dateifehler
                path = url = None
                err = str(e) or e.__class__.__name__
            GLib.idle_add(finished, path, url, err)

        def finished(path, url, err):
            self.set_title(meta.NAME)
            if err:
                self.log(_('HDSentinel-Download fehlgeschlagen: ') + err)
                self.error(_('Download fehlgeschlagen'),
                           _(i18n.key('Der Download oder das Einrichten ist fehlgeschlagen')).format(
                               err=err, url=hdsinstall.PAGE))
                return False
            self.conf['binary'] = path
            save_json(CONF_FILE, self.conf)
            self.update_hds_availability()
            self.log(_('HDSentinel eingerichtet: ') + path)
            self.error(_('HDSentinel eingerichtet'),
                       _(i18n.key('HDSentinel wurde geladen und eingerichtet')).format(path=path, url=url))
            return False
        threading.Thread(target=work, daemon=True).start()

    def open_hds_site(self):
        try:
            Gio.AppInfo.launch_default_for_uri(meta.HDSENTINEL_URL, None)
        except GLib.Error as e:
            self.error(_('Fehler'), str(e))

    def hds_vanished(self):
        """HDSentinel ist waehrend des Betriebs verschwunden: auf eigene Werte umschalten, Hinweis zeigen."""
        self.conf['backend'] = 'smartctl'
        self.lookup_action('backend').set_state(GLib.Variant('s', 'smartctl'))
        self.sync_src_buttons()
        self.update_hds_availability()
        self.log(_('HDSentinel nicht mehr gefunden – Umschaltung auf eigene Werte.'))
        self.first_run_hint(force=True)
        self.refresh()

    def first_run_hint(self, force=False):
        if self.hds_available() or self.offline or getattr(self, '_hint_open', False):
            return False
        if getattr(self, '_pw_open', False):  # nicht gleichzeitig mit dem Passwortdialog
            GLib.timeout_add(1500, self.first_run_hint, force)
            return False
        if self.conf.get('hds_hint_shown') and not force:
            return False
        self._hint_open = True
        d = Gtk.AlertDialog()
        d.set_message(_('HDSentinel ist optional'))
        d.set_detail(_(i18n.key('JSDriveProbe arbeitet auch ohne')).format(url=meta.HDSENTINEL_URL))
        d.set_buttons([_('Herunterladen und einrichten'), _('Zur Download-Seite'), _('Schließen')])
        d.set_cancel_button(2)

        def done(dlg, res):
            self._hint_open = False
            try:
                n = dlg.choose_finish(res)
            except GLib.Error:
                return
            if n == 0:
                self.install_hds()
            elif n == 1:
                self.open_hds_site()
        d.choose(self, None, done)
        self.conf['hds_hint_shown'] = True
        save_json(CONF_FILE, self.conf)
        return False

    # ---------------- Aktionen / Menue
    def _act(self, name, cb, accel=None, state=None):
        if state is None:
            a = Gio.SimpleAction.new(name, None)
            a.connect('activate', lambda *a: cb())
        else:
            a = Gio.SimpleAction.new_stateful(name, None, GLib.Variant('b', state))
            a.connect('change-state', lambda act, v: (act.set_state(v), cb(v.get_boolean())))
        self.add_action(a)
        if accel:
            self.get_application().set_accels_for_action('win.' + name, [accel])
        return a

    def _actions(self):
        self._act('refresh', self.refresh, 'F5')
        self._act('openfile', self.open_file_dialog, '<Control>o')
        self._act('quit', self.close, '<Control>q')
        self._act('aam', self.aam_dialog, '<Control>a')
        self._act('config', self.config_dialog)
        self._act('save_txt', lambda: self.save_report('txt'))
        self._act('save_html', lambda: self.save_report('html'))
        self._act('save_mht', lambda: self.save_report('mht'))
        self._act('save_xml', lambda: self.save_report('xml'))
        self._act('about', self.about)
        self._act('hds_site', self.install_hds)
        self._act('help', self.help_dialog, 'F1')
        self._act('autorefresh', self.toggle_auto, state=bool(self.conf['interval']))
        a = Gio.SimpleAction.new_stateful('backend', GLib.VariantType('s'),
                                          GLib.Variant('s', self.conf.get('backend', 'hdsentinel')))
        a.connect('activate', self.on_backend)
        self.add_action(a)

    def on_lang_toggle(self, btn, key):
        if btn.get_active() and self.conf.get('lang') != key:
            GLib.idle_add(self.get_application().switch_language, self, key)

    def on_src_toggle(self, btn, key):
        if btn.get_active() and not getattr(self, '_sync', False) and self.conf.get('backend') != key:
            self.lookup_action('backend').activate(GLib.Variant('s', key))

    def sync_src_buttons(self):
        self._sync = True
        for k, b in self.src_btn.items():
            b.set_active(self.conf.get('backend', 'hdsentinel') == k)
        self._sync = False

    def on_backend(self, action, value):
        if value.get_string() == 'hdsentinel' and not self.hds_available():
            self.sync_src_buttons()
            return
        action.set_state(value)
        self.conf['backend'] = value.get_string()
        save_json(CONF_FILE, self.conf)
        self.log(_('Datenquelle: ') + self.conf['backend'])
        self.sync_src_buttons()
        self.refresh()

    def menubar(self):
        m = Gio.Menu()
        f = Gio.Menu()
        f.append(_('Report-Datei laden …'), 'win.openfile')
        f.append(_('Einstellungen …'), 'win.config')
        f.append(_('Beenden'), 'win.quit')
        m.append_submenu(_('Datei'), f)
        d = Gio.Menu()
        d.append(_('Aktualisieren'), 'win.refresh')
        d.append(_('Akustik-Management …'), 'win.aam')
        m.append_submenu(_('Laufwerk'), d)
        v = Gio.Menu()
        v.append(_('Automatisch aktualisieren'), 'win.autorefresh')
        m.append_submenu(_('Ansicht'), v)
        r = Gio.Menu()
        r.append(_('Als Text speichern (TXT) …'), 'win.save_txt')
        r.append(_('Als HTML speichern …'), 'win.save_html')
        r.append(_('Als MHT speichern …'), 'win.save_mht')
        r.append(_('Als XML speichern …'), 'win.save_xml')
        m.append_submenu(_('Bericht'), r)
        h = Gio.Menu()
        h.append(_('Aufrufparameter / Hilfe'), 'win.help')
        h.append(_('HDSentinel herunterladen'), 'win.hds_site')
        h.append(_('Info'), 'win.about')
        m.append_submenu(_('Hilfe'), h)
        return m

    # ---------------- Aufbau
    def _build(self):
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(outer)

        # Werkzeugleiste
        tb = Gtk.Box(spacing=4)
        tb.set_margin_start(6)
        tb.set_margin_top(4)
        tb.set_margin_bottom(4)
        for icon, tip, act in [
            ('view-refresh-symbolic', _('Aktualisieren (F5)'), 'win.refresh'),
            ('document-open-symbolic', _('Gespeicherten Bericht ansehen (offline)'), 'win.openfile'),
            ('document-save-symbolic', _('Bericht als Text speichern'), 'win.save_txt'),
            ('audio-volume-high-symbolic', _('Akustik-Management'), 'win.aam'),
            ('preferences-system-symbolic', _('Einstellungen'), 'win.config'),
            ('help-about-symbolic', _('Hilfe'), 'win.help'),
        ]:
            b = Gtk.Button.new_from_icon_name(icon)
            b.set_tooltip_text(tip)
            b.set_action_name(act)
            tb.append(b)
        self.spinner = Gtk.Spinner()
        self.spinner.set_margin_start(10)
        tb.append(self.spinner)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        tb.append(spacer)
        lab = Gtk.Label(label=_('Datenquelle:'))
        lab.set_margin_end(6)
        tb.append(lab)
        seg = Gtk.Box()
        seg.add_css_class('linked')
        seg.set_margin_end(8)
        self.src_btn, first = {}, None
        for key, text, tip in (('hdsentinel', _('HDSentinel-Werte'), _('Werte und Bewertung von HDSentinel')),
                               ('smartctl', _('Eigene Werte'),
                                _('Eigene Auswertung auf Basis von smartctl (mit zusätzlichen Hinweisen)'))):
            b = Gtk.ToggleButton(label=text)
            b.set_tooltip_text(tip)
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.set_active(self.conf.get('backend', 'hdsentinel') == key)
            b.connect('toggled', self.on_src_toggle, key)
            seg.append(b)
            self.src_btn[key] = b
        tb.append(seg)
        lseg = Gtk.Box()
        lseg.add_css_class('linked')
        lseg.set_margin_end(8)
        lseg.set_tooltip_text(_('Sprache'))
        lfirst = None
        for key, text in (('de', 'DE'), ('en', 'EN')):
            b = Gtk.ToggleButton(label=text)
            if lfirst is None:
                lfirst = b
            else:
                b.set_group(lfirst)
            b.set_active(self.conf.get('lang', 'de') == key)
            b.connect('toggled', self.on_lang_toggle, key)
            lseg.append(b)
        tb.append(lseg)
        outer.append(tb)
        outer.append(Gtk.Separator())

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)
        outer.append(paned)

        # Linke Seite
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        left.set_size_request(290, -1)
        self.disklist = Gtk.ListBox()
        self.disklist.connect('row-selected', self.on_select)
        sw = Gtk.ScrolledWindow()
        sw.set_child(self.disklist)
        sw.set_vexpand(True)
        left.append(sw)
        left.append(Gtk.Separator())
        self.partbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sw2 = Gtk.ScrolledWindow()
        sw2.set_child(self.partbox)
        sw2.set_min_content_height(150)
        left.append(sw2)
        paned.set_start_child(left)
        paned.set_shrink_start_child(False)
        paned.set_position(300)

        # Notebook
        self.nb = Gtk.Notebook()
        paned.set_end_child(self.nb)
        self._tab_overview()
        self._tab_temp()
        self._tab_smart()
        self._tab_info()
        self._tab_log()

        outer.append(Gtk.Separator())
        self.status = Gtk.Label(label=_('Bereit.'), xalign=0)
        self.status.set_margin_start(6)
        self.status.set_margin_top(2)
        self.status.set_margin_bottom(2)
        outer.append(self.status)

    def _label(self, text='', bold=False, xalign=0.0):
        l = Gtk.Label(label=text, xalign=xalign)
        if bold:
            l.add_css_class('big')
        return l

    def _tab_overview(self):
        g = Gtk.Grid(column_spacing=14, row_spacing=8)
        g.set_margin_start(14)
        g.set_margin_end(14)
        g.set_margin_top(12)
        self.icon = Gtk.DrawingArea()
        self.icon.set_content_width(140)
        self.icon.set_content_height(110)
        self.icon.set_draw_func(lambda a, cr, w, h: draw_disk_icon(
            cr, w, h, *(self._icon_state)))
        self._icon_state = ('HDD', 'unknown')
        g.attach(self.icon, 0, 0, 1, 4)
        self.ov = {}
        rows = [(_('Leistung:'), 'perf'), (_('Gesundheit:'), 'health'),
                (_('Aktuelle Temperatur:'), 'temp'), (_('Max. Temperatur (Lebensdauer):'), 'maxtemp')]
        for i, (lab, key) in enumerate(rows):
            g.attach(self._label(lab), 1, i, 1, 1)
            pb = Bar()
            pb.set_size_request(220, -1)
            pb.set_valign(Gtk.Align.CENTER)
            g.attach(pb, 2, i, 1, 1)
            self.ov[key] = pb
        self.ov_perf_txt = self._label('', True)
        self.ov_health_txt = self._label('', True)
        g.attach(self.ov_perf_txt, 3, 0, 1, 1)
        g.attach(self.ov_health_txt, 3, 1, 1, 1)
        self.statusbox = Gtk.Label(xalign=0, yalign=0, wrap=True)
        self.statusbox.add_css_class('statusbox')
        self.statusbox.set_hexpand(True)
        self.statusbox.set_size_request(-1, 90)
        g.attach(self.statusbox, 0, 4, 4, 1)
        self.hintbox = Gtk.Label(xalign=0, yalign=0, wrap=True)
        self.hintbox.add_css_class('hintbox')
        self.hintbox.set_visible(False)
        g.attach(self.hintbox, 0, 5, 4, 1)
        self.actions_lbl = self._label('', True)
        g.attach(self.actions_lbl, 0, 6, 4, 1)
        # Lesetest (nur fuer Geraete ohne S.M.A.R.T., z.B. USB-Sticks)
        self.rtbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.rtbox.add_css_class('hintbox')
        self.rtbox.append(self._label(_('Lesetest (nur lesend)'), True))
        rtinfo = Gtk.Label(xalign=0, wrap=True, label=_(i18n.key('Liest das Gerät einmal komplett')))
        self.rtbox.append(rtinfo)
        rrow = Gtk.Box(spacing=8)
        self.rt_start = Gtk.Button(label=_('Lesetest starten'))
        self.rt_stop = Gtk.Button(label=_('Abbrechen'))
        self.rt_bar = Bar(hexpand=True)
        self.rt_bar.add_css_class('good')
        rrow.append(self.rt_start)
        rrow.append(self.rt_stop)
        rrow.append(self.rt_bar)
        self.rtbox.append(rrow)
        self.rt_res = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.rtbox.append(self.rt_res)
        self.rt_start.connect('clicked', lambda *a: self.readtest_start())
        self.rt_stop.connect('clicked', lambda *a: self.rt_cancel.set())
        self.rtbox.set_visible(False)
        g.attach(self.rtbox, 0, 7, 4, 1)
        self.facts = Gtk.Grid(column_spacing=14, row_spacing=3)
        g.attach(self.facts, 0, 8, 4, 1)
        self.hchart = Chart('%', 0, 100)
        hb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hb.append(self._label(_('Gesundheit (%) im Verlauf'), True))
        hb.append(self.hchart)
        g.attach(hb, 0, 9, 4, 1)
        g.set_vexpand(True)
        sw = Gtk.ScrolledWindow()
        sw.set_child(g)
        self.nb.append_page(sw, Gtk.Label(label=_('Übersicht')))

    def _tab_temp(self):
        g = Gtk.Grid(column_spacing=14, row_spacing=6)
        g.set_margin_start(14)
        g.set_margin_top(12)
        g.set_margin_end(14)
        self.tv = {}
        rows = [(_('Aktuelle Temperatur:'), 'cur'), (_('Durchschnitt (heute):'), 'avg'),
                (_('Maximum (heute):'), 'maxd'), (_('Maximum (gesamte Lebensdauer):'), 'maxl'),
                (_('Maximum (je gemessen):'), 'maxe'), (_('Minimum (je gemessen):'), 'mine')]
        for i, (lab, key) in enumerate(rows):
            g.attach(self._label(lab), 0, i, 1, 1)
            pb = Bar()
            pb.set_size_request(240, -1)
            g.attach(pb, 1, i, 1, 1)
            ts = self._label('')
            ts.add_css_class('dim')
            g.attach(ts, 2, i, 1, 1)
            self.tv[key] = (pb, ts)
        self.temp_msg = Gtk.Label(xalign=0, wrap=True)
        self.temp_msg.add_css_class('statusbox')
        self.temp_msg.add_css_class('st-unknown')
        g.attach(self.temp_msg, 0, 6, 3, 1)
        self.tchart = Chart('°C')
        g.attach(self._label(_('Temperaturverlauf (°C)'), True), 0, 7, 3, 1)
        g.attach(self.tchart, 0, 8, 3, 1)
        g.set_vexpand(True)
        self.nb.append_page(g, Gtk.Label(label=_('Temperatur')))

    def _tab_smart(self):
        self.smart_store = Gtk.ListStore(str, str, str, str, str, str, str, str, str)
        self.smart_tree = Gtk.TreeView(model=self.smart_store)
        self.smart_tree.set_grid_lines(Gtk.TreeViewGridLines.HORIZONTAL)
        self.smart_cols = []
        sw = Gtk.ScrolledWindow()
        sw.set_child(self.smart_tree)
        sw.set_vexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(sw)
        self.smart_flags = Gtk.Label(xalign=0, wrap=True)
        self.smart_flags.set_margin_start(8)
        self.smart_flags.set_margin_bottom(6)
        box.append(self.smart_flags)
        self.smart_tree.get_selection().connect('changed', self.on_smart_sel)
        self.nb.append_page(box, Gtk.Label(label='S.M.A.R.T.'))

    def _tab_info(self):
        self.info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sw = Gtk.ScrolledWindow()
        sw.set_child(self.info_box)
        self.nb.append_page(sw, Gtk.Label(label=_('Information')))

    def _tab_log(self):
        self.logbuf = Gtk.TextBuffer()
        tv = Gtk.TextView(buffer=self.logbuf, editable=False, monospace=True)
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow()
        sw.set_child(tv)
        self.logview = tv
        self.nb.append_page(sw, Gtk.Label(label=_('Protokoll')))

    # ---------------- Hilfsfunktionen
    def log(self, msg):
        end = self.logbuf.get_end_iter()
        self.logbuf.insert(end, time.strftime('[%H:%M:%S] ') + msg + '\n')
        GLib.idle_add(lambda: self.logview.scroll_to_iter(self.logbuf.get_end_iter(), 0, False, 0, 0) and False)

    def set_status(self, text):
        self.status.set_text(text)

    def error(self, title, text):
        d = Gtk.AlertDialog()
        d.set_message(title)
        d.set_detail(text)
        d.show(self)

    def apply_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        n = int(self.conf.get('interval') or 0)
        if n > 0 and not self.offline:
            self.timer = GLib.timeout_add_seconds(n, lambda: (self.refresh(), True)[1])

    def toggle_auto(self, on):
        if on and not self.conf['interval']:
            self.conf['interval'] = 60
        if not on:
            self.conf['interval'] = 0
        save_json(CONF_FILE, self.conf)
        self.apply_timer()

    def dev_args(self):
        mode, lst = self.conf['dev_mode'], self.conf['dev_list'].strip().replace(' ', '')
        if mode == 'default' or not lst:
            return []
        return ['-' + mode, lst]

    # ---------------- Authentifizierung
    def with_auth(self, fn, argv=None):
        if os.geteuid() == 0 or self.runner.password is not None or not self.runner.needs_password(
                argv or self.probe_argv()):
            fn()
            return
        self.password_dialog(fn)

    def password_dialog(self, fn, msg=None):
        msg = msg or (_('Das Lesen der Laufwerksdaten benötigt Administratorrechte (sudo).') if self.smart_mode()
                      else _('HDSentinel benötigt Administratorrechte (sudo).'))
        win = Gtk.Window(title=_('Passwort erforderlich'), modal=True, transient_for=self)
        self._pw_open = True
        win.connect('close-request', lambda *a: setattr(self, '_pw_open', False))
        win.set_default_size(380, 140)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for s in ('top', 'bottom', 'start', 'end'):
            getattr(box, f'set_margin_{s}')(14)
        win.set_child(box)
        box.append(Gtk.Label(label=msg + _('\nBitte das sudo-Passwort eingeben:'), xalign=0))
        entry = Gtk.PasswordEntry(show_peek_icon=True)
        box.append(entry)
        err = Gtk.Label(xalign=0)
        box.append(err)
        bb = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        cancel = Gtk.Button(label=_('Abbrechen'))
        ok = Gtk.Button(label='OK')
        ok.add_css_class('suggested-action')
        bb.append(cancel)
        bb.append(ok)
        box.append(bb)

        def submit(*a):
            pw = entry.get_text()
            ok.set_sensitive(False)
            err.set_text(_('Prüfe …'))

            def work():
                good = self.runner.check_password(pw)
                GLib.idle_add(done, good, pw)
            threading.Thread(target=work, daemon=True).start()

        def done(good, pw):
            if good:
                self.runner.password = pw
                win.close()
                self.log(_('sudo-Authentifizierung erfolgreich.'))
                fn()
            else:
                ok.set_sensitive(True)
                err.set_text(_('Falsches Passwort oder keine sudo-Berechtigung.'))
                entry.set_text('')
                entry.grab_focus()
        ok.connect('clicked', submit)
        entry.connect('activate', submit)
        cancel.connect('clicked', lambda *a: (win.close(), self.set_status(_('Abgebrochen.'))))
        win.present()
        entry.grab_focus()

    # ---------------- Lesetest
    def update_rt_ui(self):
        d = self.cur()
        show = bool(d and d.nosmart and not self.offline)
        self.rtbox.set_visible(show)
        if not show:
            return
        st = self.rt.get(d.device, {})
        running = self.rt_running == d.device
        self.rt_start.set_sensitive(self.rt_running is None)
        self.rt_stop.set_visible(running)
        self.rt_bar.set_visible(running or st.get('frac') is not None)
        self.rt_bar.set_fraction(st.get('frac') or 0)
        self.rt_bar.set_text(st.get('bar', ''))
        self.rt_res.set_text(st.get('text', ''))

    def readtest_start(self):
        d = self.cur()
        if not d or not d.nosmart or self.rt_running:
            return
        dev = d.device
        total = int(hdsparse.num(d.get('Total Size'), 0) * 1048576)
        try:
            argv = readtest.dd_argv(dev)
        except ValueError:
            self.error(_('Lesetest'), _('Dieses Gerät kann nicht getestet werden.'))
            return

        def go():
            self.rt_running = dev
            self.rt_cancel = threading.Event()
            cancel = self.rt_cancel
            self.rt[dev] = {'frac': 0.0, 'bar': '0 %', 'text': _('Lesetest läuft …')}
            self.log(_('Lesetest gestartet: ') + dev)
            self.update_rt_ui()
            pre, stdin = self.runner.prefix()

            def prog(b, t):
                GLib.idle_add(self._rt_progress, dev, b, t)

            def work():
                try:
                    res = readtest.run(dev, total, prefix=pre, stdin=stdin, progress=prog, cancel=cancel)
                except Exception as e:
                    res = {'error': str(e) or e.__class__.__name__}
                GLib.idle_add(self._rt_done, dev, res)
            threading.Thread(target=work, daemon=True).start()
        self.with_auth(go, argv)

    def _rt_progress(self, dev, b, total):
        st = self.rt.setdefault(dev, {})
        frac = min(1.0, b / total) if total else 0.0
        st['frac'] = frac
        st['bar'] = f'{frac * 100:.0f} %  ({b / 1e9:.1f} / {total / 1e9:.1f} GB)'
        if self.rt_running == dev:
            self.update_rt_ui()
        return False

    @staticmethod
    def rt_text(res):
        if res.get('error'):
            return _('Lesetest fehlgeschlagen: ') + res['error']
        if not res.get('bytes') and not res.get('cancelled'):
            return _('Lesetest fehlgeschlagen: ') + ' '.join(res.get('tail') or []) [:300]
        line = _('Gelesen: {b:.2f} GB von {t:.2f} GB in {s:.0f} s  |  Ø {a:.1f} MB/s').format(
            b=res['bytes'] / 1e9, t=(res.get('total') or 0) / 1e9, s=res['seconds'], a=res['avg_mbs'])
        if res.get('min_mbs') is not None:
            line += _('  |  langsamste Phase {m:.1f} MB/s').format(m=res['min_mbs'])
        if res.get('cancelled'):
            return _('Abgebrochen. ') + line
        n = res['errors']
        if n:
            verdict = _('⚠ {n} Lesefehler! Der Datenträger ist beschädigt oder defekt – wichtige Daten jetzt sichern '
                        'und das Gerät ersetzen.').format(n=n)
        elif res.get('complete'):
            verdict = _(i18n.key('Keine Lesefehler gefunden'))
        else:
            verdict = _('Der Test endete vorzeitig (Rückgabecode {rc}); das Ergebnis ist unvollständig.').format(
                rc=res.get('rc'))
        return verdict + '\n' + line

    def _rt_done(self, dev, res):
        self.rt_running = None
        text = self.rt_text(res)
        st = self.rt.setdefault(dev, {})
        st['text'] = text
        st['bar'] = '' if res.get('error') else st.get('bar', '')
        if res.get('error') or (not res.get('bytes') and not res.get('cancelled')):
            st['frac'] = None
        if self.runner.password is not None and 'sudo' in text.lower() and not res.get('bytes'):
            self.runner.password = None  # falsches/abgelaufenes Passwort nicht behalten
        self.log(_('Lesetest beendet: ') + dev + ' – ' + text.replace('\n', ' '))
        self.update_rt_ui()
        return False

    # ---------------- Daten holen
    def _busy(self, on):
        self.busy = on
        if on:
            self.spinner.start()
        else:
            self.spinner.stop()

    def smart_mode(self):
        return self.conf.get('backend') == 'smartctl'

    def probe_argv(self):
        """Typischer sudo-Aufruf der aktuellen Datenquelle (fuer die Passwortpruefung)."""
        if self.smart_mode():
            return smartbackend.probe_argv('/dev/null', '')
        return [self.runner.binary(self.conf), '-dump'] + self.dev_args()

    def refresh_smartctl(self):
        if not smartbackend.exec_path():
            self.error(_('smartctl nicht gefunden'), _('Bitte das Paket smartmontools installieren.'))
            return

        def go():
            self._busy(True)
            self.set_status(_('Lese Laufwerksdaten (smartctl) …'))

            def work():
                try:
                    res = smartbackend.fetch(self.runner, lambda m: GLib.idle_add(self.log, m))
                    out = smartbackend.build_report(res) if res else ''
                    err = '' if res else _('smartctl lieferte keine auswertbaren Laufwerksdaten.')
                except Exception as e:
                    out, err = '', str(e)
                GLib.idle_add(self.on_result, 0 if out else 1, out, err)
            threading.Thread(target=work, daemon=True).start()
        self.with_auth(go)

    def refresh(self):
        if self.offline:
            return self.load_file(self.offline)
        if self.rt_running:
            self.set_status(_('Lesetest läuft – Aktualisierung pausiert.'))
            return
        if self.busy:
            return
        if self.smart_mode():
            return self.refresh_smartctl()
        binp = self.runner.binary(self.conf)
        if not binp:
            self.hds_vanished()
            return

        def go():
            self._busy(True)
            self.set_status(_('Lese Laufwerksdaten (HDSentinel) …'))
            argv = [binp, '-dump'] + self.dev_args()
            self.log(_('Ausführung: ') + ' '.join(shlex.quote(a) for a in argv))

            def work():
                try:
                    rc, out, err = self.runner.run(argv)
                except Exception as e:  # Timeout o.ae.
                    rc, out, err = -1, '', str(e)
                GLib.idle_add(self.on_result, rc, out, err)
            threading.Thread(target=work, daemon=True).start()
        self.with_auth(go)

    def on_result(self, rc, out, err):
        self._busy(False)
        if err.strip():
            self.log('stderr: ' + err.strip()[:800])
        if 'Physical Disk Information' not in out:
            self.log(_('Keine Laufwerksdaten erhalten (Rückgabecode {rc}).').format(rc=rc))
            self.set_status(_('Fehler beim Lesen der Laufwerksdaten.'))
            low = err.lower()
            if self.runner.password is not None and 'sudo' in low:
                self.runner.password = None
            if self.runner.password is None and 'sudo' in low and os.geteuid() != 0 and \
                    any(w in low for w in ('password', 'passwort', 'terminal')):
                # sudo wollte doch ein Passwort: nachfragen und danach erneut versuchen
                self.password_dialog(self.refresh)
                return
            self.error(_('Keine Laufwerksdaten'), (err or out or _('Keine Ausgabe von HDSentinel.'))[:600])
            return
        self.last_raw = out
        rec = not self._skip_record
        self._skip_record = False
        self.ingest(out, record=rec)

    def load_file(self, path):
        try:
            with open(path, 'rb') as f:
                txt = hdsparse.decode(f.read())
        except OSError as e:
            self.error(_('Datei nicht lesbar'), str(e))
            return False
        self.offline = path
        self.last_raw = txt
        self.log(_('Report-Datei geladen: ') + path)
        self.ingest(txt, record=False)
        self.set_title(f'{meta.NAME} – {os.path.basename(path)} (Offline)')
        return False

    def ingest(self, text, record=True):
        cur = self.disks[self.sel].device if 0 <= self.sel < len(self.disks) else None
        self.general, self.disks, self.parts = hdsparse.parse_report(text)
        # feste Reihenfolge, damit beide Datenquellen vergleichbar bleiben: NVMe zuerst, dann nach Geraetename
        self.disks.sort(key=lambda d: (not (d.device or '').startswith('/dev/nvme'),
                                       [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', d.device or '')]))
        if cur is not None:
            for i, d in enumerate(self.disks):
                if d.device == cur:
                    self.sel = i
                    break
        self.updated = time.time()
        if record:
            now = time.time()
            for d in self.disks:
                key = d.serial or d.device
                h = self.hist.setdefault(key, [])
                h.append([now, d.temperature, d.health[0]])
                del h[:-6000]
            save_json(HIST_FILE, self.hist)
        self.fill_disklist()
        self.fill_parts()
        self.show_disk()
        wd = (['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'] if i18n.LANG == 'de'
              else ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'])[time.localtime().tm_wday]
        stamp = time.strftime('%d.%m.%Y ') + wd + time.strftime(' %H:%M:%S')
        self.set_status(_('Status zuletzt aktualisiert: {stamp}  |  {n} Laufwerk(e)  |  Datenquelle: ')
                        .format(stamp=stamp, n=len(self.disks))
                        + (_('Datei') if self.offline else self.conf.get('backend', 'hdsentinel')))
        self.log(_('{n} Laufwerk(e) erkannt.').format(n=len(self.disks)))

    # ---------------- Linke Seite
    def fill_disklist(self):
        sel = self.sel
        while (r := self.disklist.get_first_child()):
            self.disklist.remove(r)
        for d in self.disks:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.add_css_class('diskrow')
            size = '' if d.size_gb is None else f'  ({d.size_gb:.1f} GB)'
            t = Gtk.Label(xalign=0, wrap=True)
            t.set_markup(f'<b>{GLib.markup_escape_text(d.model)}</b>{GLib.markup_escape_text(size)}')
            box.append(t)
            nh = len(self.hints(d))
            if nh:
                w = Gtk.Label(xalign=0)
                w.add_css_class('warnmark')
                w.set_text(_('⚠ {n} Hinweis(e) – siehe Übersicht').format(n=nh))
                box.append(w)
            sub = Gtk.Label(xalign=0)
            sub.add_css_class('dim')
            sub.set_text(f'Disk: {d.number}   {d.device}   {d.kind}')
            box.append(sub)
            for lab, val, lvl, txt in (
                (_('Gesundheit:'), d.health[0], d.level(), 'health'),
                ('Temp.:', d.temperature, temp_level(d.temperature), None),
            ):
                row = Gtk.Box(spacing=6)
                l = Gtk.Label(label=lab, xalign=0)
                l.set_size_request(80, -1)
                row.append(l)
                pb = Bar(hexpand=True)
                if txt == 'health':
                    pb.set_fraction((val or 0) / 100)
                    pb.set_text(_('keine Werte') if d.nosmart else '?' if val is None else f'{val} %')
                else:
                    pb.set_fraction(min(1, (val or 0) / 80))
                    pb.set_text('?' if val is None else f'{val} °C')
                pb.add_css_class(lvl)
                row.append(pb)
                box.append(row)
            self.disklist.append(box)
        if self.disks:
            self.sel = min(sel, len(self.disks) - 1)
            self.disklist.select_row(self.disklist.get_row_at_index(self.sel))

    def fill_parts(self):
        while (r := self.partbox.get_first_child()):
            self.partbox.remove(r)
        for p in self.parts:
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            b.add_css_class('diskrow')
            t = Gtk.Label(xalign=0)
            t.set_markup(f'<b>{GLib.markup_escape_text(p["name"])}</b>   <span foreground="#777">'
                         f'({fmt_gb(p["total_mb"])})  {GLib.markup_escape_text(p["fs"] and "")}</span>')
            b.append(t)
            pb = Bar()
            tot = p['total_mb'] or 1
            pb.set_fraction(p['free_mb'] / tot)
            pb.set_text(_('Frei: ') + fmt_gb(p['free_mb']))
            pb.add_css_class('space')
            b.append(pb)
            self.partbox.append(b)
        if not self.parts:
            self.partbox.append(self._label(_('  Keine Partitionsdaten'), False))

    def on_select(self, lb, row):
        if row is None:
            return
        self.sel = row.get_index()
        self.show_disk()

    # ---------------- Anzeige
    def cur(self):
        if 0 <= self.sel < len(self.disks):
            return self.disks[self.sel]
        return None

    def show_disk(self):
        d = self.cur()
        if not d:
            return
        self.set_title(f'Disk: {d.number}, {d.model} [{d.serial}] – ' + meta.NAME
                       + (' (Offline)' if self.offline else ''))
        self._icon_state = (d.kind, d.level())
        self.icon.queue_draw()
        lvl = d.level()
        for key, (pct, word) in (('perf', d.performance), ('health', d.health)):
            pb = self.ov[key]
            for c in ('good', 'warn', 'bad', 'unknown'):
                pb.remove_css_class(c)
            pb.add_css_class(lvl if key == 'health' else
                             ('unknown' if pct is None else ('good' if pct >= 70 else 'warn' if pct >= 40 else 'bad')))
            pb.set_fraction((pct or 0) / 100)
            pb.set_text('?' if pct is None else f'{pct} %')
        self.ov_perf_txt.set_text(i18n.loc(d.performance[1]))
        self.ov_health_txt.set_text(_('keine S.M.A.R.T.-Werte') if d.nosmart else i18n.loc(d.health[1]))
        self.update_rt_ui()
        self._set_temp_bar(self.ov['temp'], d.temperature)
        self._set_temp_bar(self.ov['maxtemp'], d.max_temperature)

        is_act = lambda t: t.lower().startswith(('no actions', 'action', 'keine maßnahmen', 'maßnahme'))
        hints = self.hints(d)
        body = [t for t in d.text if not is_act(t) and not t.lower().startswith(('hinweis', 'note:'))]
        acts = [t for t in d.text if is_act(t)]
        self.hintbox.set_visible(bool(hints))
        esc = GLib.markup_escape_text
        parts = []
        for h in hints:
            f, adv = self.split_hint(h)
            parts.append('• ' + esc(f) + (f"\n   <span weight='normal'>{esc(_('Empfehlung: '))}{esc(adv)}</span>" if adv else ''))
        self.hintbox.set_markup(_('⚠ Zusätzliche Auffälligkeiten (eigene Auswertung, bitte beachten):\n')
                                + '\n'.join(parts) if hints else '')
        for c in ('st-good', 'st-warn', 'st-bad', 'st-unknown'):
            self.statusbox.remove_css_class(c)
        self.statusbox.add_css_class('st-' + lvl)
        self.statusbox.set_text('\n'.join(body) if body else _('Keine Statusmeldung verfügbar.'))
        self.actions_lbl.set_text('\n'.join(acts))

        while (r := self.facts.get_first_child()):
            self.facts.remove(r)
        facts = [(_('Betriebszeit:'), 'Power On Time'), (_('Geschätzte Restlebensdauer:'), 'Estimated Remaining Lifetime'),
                 (_('Gesamtschreibmenge:'), 'Lifetime Writes'), (_('Schnittstelle:'), 'Interface'),
                 ('Firmware:', 'Firmware Revision'), (_('Seriennummer:'), 'Hard Disk Serial Number'),
                 (_('Gerät:'), 'Hard Disk Device'), (_('Kapazität:'), 'Total Size')]
        i = 0
        for lab, key in facts:
            v = d.get(key)
            if not v:
                continue
            if key in ('Power On Time', 'Estimated Remaining Lifetime'):
                v = i18n.loc(v)
            if key == 'Total Size':
                v = f'{v}  ({d.size_gb:.1f} GB)' if d.size_gb else v
            self.facts.attach(self._label(lab), 0, i, 1, 1)
            self.facts.attach(self._label(v, True), 1, i, 1, 1)
            i += 1

        hist = self.hist.get(d.serial or d.device, [])
        self.hchart.set_points([(t, h) for t, _t, h in hist if h is not None])
        self.fill_temp(d, hist)
        self.fill_smart(d)
        self.fill_info(d)

    @staticmethod
    def hints(d):
        return [t.split(':', 1)[1].strip() for t in d.text if t.lower().startswith(('hinweis:', 'note:'))]

    @staticmethod
    def split_hint(h):
        for sep in (' – Empfehlung: ', ' – Recommendation: '):
            if sep in h:
                f, adv = h.split(sep, 1)
                return f, adv
        return h, ''

    def _set_temp_bar(self, pb, t):
        for c in ('good', 'warn', 'bad', 'unknown'):
            pb.remove_css_class(c)
        pb.add_css_class(temp_level(t))
        pb.set_fraction(min(1, (t or 0) / 80))
        pb.set_text('?' if t is None else f'{t:g} °C')

    def fill_temp(self, d, hist):
        pts = [(t, v) for t, v, _ in hist if v is not None]
        today = time.strftime('%Y%m%d')
        td = [v for t, v in pts if time.strftime('%Y%m%d', time.localtime(t)) == today]
        fmt = lambda t: time.strftime('%d.%m.%Y %H:%M:%S', time.localtime(t))

        def put(key, val, ts=None):
            pb, lab = self.tv[key]
            self._set_temp_bar(pb, val)
            lab.set_text(ts or '')
        put('cur', d.temperature)
        put('avg', round(sum(td) / len(td), 2) if td else None)
        put('maxd', max(td) if td else None)
        put('maxl', d.max_temperature)
        if pts:
            mx = max(pts, key=lambda p: p[1])
            mn = min(pts, key=lambda p: p[1])
            put('maxe', mx[1], fmt(mx[0]))
            put('mine', mn[1], fmt(mn[0]))
        else:
            put('maxe', None)
            put('mine', None)
        t = d.temperature
        if t is None:
            msg = _('Für dieses Laufwerk ist keine Temperaturinformation verfügbar.')
        elif t < 50:
            msg = _('Die Temperatur ist in Ordnung.')
        elif t < 60:
            msg = _('Die Temperatur ist erhöht. Auf ausreichende Kühlung achten.')
        else:
            msg = _('Die Temperatur ist zu hoch! Kühlung prüfen.')
        crit = d.get('Critical Composite Temperature Threshold')
        warn = d.get('Warning Composite Temperature Threshold')
        if warn or crit:
            msg += _('\nWarnschwelle: {w}   Kritische Schwelle: {c}').format(w=warn or '?', c=crit or '?')
        self.temp_msg.set_text(msg)
        self.tchart.set_points(pts)

    def fill_smart(self, d):
        for c in self.smart_cols:
            self.smart_tree.remove_column(c)
        self.smart_cols = []
        self.smart_store.clear()
        if d.smart_kind == 'ata':
            heads = [_('Nr.'), _('Attribut'), _('Schw.'), _('Wert'), 'Worst', _('Daten'), 'Status']
            idx = [0, 1, 2, 3, 4, 5, 6]
        else:
            heads = [_('Attribut'), _('Schwelle'), _('Wert')]
            idx = [1, 2, 3]
        # Spalten: 0 no,1 name,2 thr,3 value,4 worst,5 data,6 status,7 flags,8 bg
        for h, i in zip(heads, idx):
            r = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(h, r, text=i, background=8)
            col.set_resizable(True)
            if h == _('Attribut'):
                col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                col.set_fixed_width(380)
            self.smart_tree.append_column(col)
            self.smart_cols.append(col)
        hl_ids, hl_names = set(), set()
        for h in self.hints(d):
            m = re.match(r'#(\d+)\s', h)
            if m:
                hl_ids.add(m.group(1))
            hl_names.add(h.split(':')[0].strip())
        for r in d.smart:
            st = r['status']
            bg = None
            if (r['no'] and r['no'] in hl_ids) or (not r['no'] and r['name'] in hl_names):
                bg = '#ffb74d'
            if st and not st.upper().startswith('OK'):
                bg = '#ffb4b4'
            self.smart_store.append([r['no'], r['name'], r['thr'], r['value'], r['worst'],
                                     r['data'], st, r['flags'], bg])
        self.smart_flags.set_text('')

    def on_smart_sel(self, sel):
        m, it = sel.get_selected()
        if it:
            fl = m[it][7]
            self.smart_flags.set_text(('Flags: ' + fl) if fl else '')

    def fill_info(self, d):
        while (r := self.info_box.get_first_child()):
            self.info_box.remove(r)
        g = self.general
        if g:
            self._info_section(_('Allgemein'), [(k, g[k]) for k in
                                             ('Computer Name', 'OS Version', 'Installed Version') if k in g])
        for name, items in d.sections:
            self._info_section(name, items)

    def _info_section(self, name, items):
        h = Gtk.Label(label=name, xalign=0)
        h.add_css_class('sect')
        self.info_box.append(h)
        grid = Gtk.Grid(column_spacing=24, row_spacing=2)
        grid.set_margin_start(16)
        grid.set_margin_top(4)
        grid.set_margin_bottom(8)
        for i, (k, v) in enumerate(items):
            a = Gtk.Label(label=k, xalign=0, selectable=True)
            b = Gtk.Label(label=v, xalign=0, selectable=True, wrap=True)
            a.set_size_request(340, -1)
            grid.attach(a, 0, i, 1, 1)
            grid.attach(b, 1, i, 1, 1)
        self.info_box.append(grid)

    # ---------------- Dialoge
    def open_file_dialog(self):
        dlg = Gtk.FileDialog(title=_('Gespeicherten Bericht (Text) laden'))
        flt = Gtk.FileFilter()
        flt.set_name(_('Textberichte (*.txt)'))
        flt.add_pattern('*.txt')
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(flt)
        allf = Gtk.FileFilter()
        allf.set_name(_('Alle Dateien'))
        allf.add_pattern('*')
        store.append(allf)
        dlg.set_filters(store)
        try:
            dlg.set_initial_folder(Gio.File.new_for_path(HERE))
        except Exception:
            pass

        def done(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            self.load_file(f.get_path())
        dlg.open(self, None, done)

    def save_report(self, fmt):
        if self.offline:
            self.error(_('Nicht möglich'), _('Im Offline-Modus (Report-Datei) kann kein neuer Bericht erzeugt werden.'))
            return
        if self.smart_mode():
            if fmt != 'txt':
                self.error(_('Nicht möglich'), _(i18n.key('Mit dem smartctl-Backend ist nur')))
                return
            dlg = Gtk.FileDialog(title=_('Bericht speichern (TXT)'))
            dlg.set_initial_name('report.txt')

            def chosen_txt(d, res):
                try:
                    path = d.save_finish(res).get_path()
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(self.last_raw)
                    self.set_status(_('Bericht gespeichert: ') + path)
                    self.log(_('Bericht gespeichert: ') + path)
                except (GLib.Error, OSError) as e:
                    if not isinstance(e, GLib.Error):
                        self.error(_('Speichern fehlgeschlagen'), str(e))
            dlg.save(self, None, chosen_txt)
            return
        dlg = Gtk.FileDialog(title=_('Bericht speichern ({fmt})').format(fmt=fmt.upper()))
        dlg.set_initial_name('report.' + fmt)
        binp = self.runner.binary(self.conf)
        if not binp:
            self.error(_('HDSentinel nicht gefunden'), _('Pfad unter Einstellungen angeben.'))
            return

        def chosen(d, res):
            try:
                path = d.save_finish(res).get_path()
            except GLib.Error:
                return

            def go():
                self._busy(True)
                self.set_status(_('Erzeuge Bericht …'))
                opt = {'txt': '', 'html': '-html', 'mht': '-mht', 'xml': '-xml'}[fmt]
                cmd = ' '.join(shlex.quote(x) for x in [binp] + self.dev_args()) + \
                    f' {opt} -r {shlex.quote(path)}; chown {os.getuid()}:{os.getgid()} {shlex.quote(path)}'
                self.log(_('Bericht: ') + cmd)

                def work():
                    try:
                        rc, out, err = self.runner.run(['sh', '-c', cmd])
                    except Exception as e:
                        rc, out, err = -1, '', str(e)
                    GLib.idle_add(rep_done, rc, err, path)
                threading.Thread(target=work, daemon=True).start()

            def rep_done(rc, err, path):
                self._busy(False)
                ok = os.path.exists(path) and os.path.getsize(path) > 0
                self.log((_('Bericht gespeichert: ') + path if ok else _('Bericht FEHLGESCHLAGEN')) + ' ' + err.strip()[:300])
                self.set_status(_('Bericht gespeichert: ') + path if ok else _('Bericht konnte nicht erzeugt werden.'))
                if not ok:
                    self.error(_('Bericht fehlgeschlagen'), err or _('Keine Datei erzeugt.'))
            self.with_auth(go, ['sh', '-c', 'true'])
        dlg.save(self, None, chosen)

    def aam_dialog(self):
        d = self.cur()
        if not d:
            return
        if self.smart_mode():
            self.error(_('Akustik-Management'), _(i18n.key('Das Setzen des Akustik-Levels')))
            return
        win = Gtk.Window(title=_('Akustik-Management (AAM)'), modal=True, transient_for=self)
        win.set_default_size(460, 300)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for s in ('top', 'bottom', 'start', 'end'):
            getattr(box, f'set_margin_{s}')(14)
        win.set_child(box)
        box.append(self._label(_('Laufwerk {n}: {model} ({dev})').format(n=d.number, model=d.model, dev=d.device), True))
        info = [(k, v) for k, v in d.get('Acoustic Management Configuration', []) or []]
        sect = dict(d.sections).get('Acoustic Management Configuration', [])
        if sect:
            for k, v in sect:
                box.append(self._label(f'{k}: {v}'))
        else:
            box.append(self._label(_('Für dieses Laufwerk wurden keine AAM-Informationen gemeldet.')))
        box.append(Gtk.Separator())
        box.append(self._label(_('Neuer Level (80h = leise … FEh = schnell/laut):')))
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 128, 254, 2)
        scale.set_value(192)
        scale.set_draw_value(True)
        scale.add_mark(128, Gtk.PositionType.BOTTOM, _('Leise'))
        scale.add_mark(192, Gtk.PositionType.BOTTOM, _('Ausgewogen'))
        scale.add_mark(254, Gtk.PositionType.BOTTOM, _('Laut'))
        box.append(scale)
        allchk = Gtk.CheckButton(label=_('Auf ALLE Laufwerke anwenden'))
        box.append(allchk)
        res = Gtk.Label(xalign=0, wrap=True)
        box.append(res)
        bb = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        close = Gtk.Button(label=_('Schließen'))
        apply_ = Gtk.Button(label=_('Anwenden'))
        apply_.add_css_class('suggested-action')
        bb.append(close)
        bb.append(apply_)
        box.append(bb)
        close.connect('clicked', lambda *a: win.close())

        def do_apply(*a):
            lvl = f'{int(scale.get_value()):02X}'
            drive = 'ALL' if allchk.get_active() else str(d.number)
            binp = self.runner.binary(self.conf)
            if not binp or self.offline:
                res.set_text(_('Nur im Online-Modus mit gefundenem HDSentinel möglich.'))
                return

            def go():
                argv = [binp, '-setaam', drive, lvl]
                self.log(_('Ausführung: ') + ' '.join(argv))
                res.set_text(_('Wird gesetzt …'))

                def work():
                    try:
                        rc, out, err = self.runner.run(argv)
                    except Exception as e:
                        rc, out, err = -1, '', str(e)
                    GLib.idle_add(lambda: (res.set_text((out or err or _('Fertig (Code {rc})').format(rc=rc)).strip()[:400]),
                                           self.log('AAM: ' + (out or err).strip()[:300]), self.refresh()))
                threading.Thread(target=work, daemon=True).start()
            self.with_auth(go, [binp, '-setaam', drive, lvl])
        apply_.connect('clicked', do_apply)
        win.present()

    def config_dialog(self):
        win = Gtk.Window(title=_('Einstellungen'), modal=True, transient_for=self)
        win.set_default_size(560, 340)
        g = Gtk.Grid(column_spacing=10, row_spacing=10)
        for s in ('top', 'bottom', 'start', 'end'):
            getattr(g, f'set_margin_{s}')(14)
        win.set_child(g)
        g.attach(Gtk.Label(label=_('Pfad zu HDSentinel:'), xalign=0), 0, 0, 1, 1)
        path = Gtk.Entry(hexpand=True, text=self.conf['binary'],
                         placeholder_text=self.runner.binary(self.conf) or _('nicht gefunden'))
        g.attach(path, 1, 0, 1, 1)
        g.attach(Gtk.Label(label=_('Geräteauswahl:'), xalign=0), 0, 1, 1, 1)
        modes = [('default', _('Standard (automatisch)')), ('dev', _('-dev  nur dieses Gerät')),
                 ('devs', _('-devs  zusätzliche Geräte')), ('onlydevs', _('-onlydevs  nur diese Geräte')),
                 ('nodevs', _('-nodevs  Geräte ausschließen'))]
        combo = Gtk.DropDown.new_from_strings([m[1] for m in modes])
        combo.set_selected([m[0] for m in modes].index(self.conf['dev_mode']))
        g.attach(combo, 1, 1, 1, 1)
        g.attach(Gtk.Label(label=_('Geräteliste (z.B. /dev/sda,/dev/sdb):'), xalign=0), 0, 2, 1, 1)
        devs = Gtk.Entry(text=self.conf['dev_list'])
        g.attach(devs, 1, 2, 1, 1)
        g.attach(Gtk.Label(label=_('Auto-Aktualisierung (Sekunden, 0 = aus):'), xalign=0), 0, 3, 1, 1)
        spin = Gtk.SpinButton.new_with_range(0, 86400, 10)
        spin.set_value(self.conf['interval'])
        g.attach(spin, 1, 3, 1, 1)
        g.attach(Gtk.Label(label=_('Datenquelle (Backend):'), xalign=0), 0, 4, 1, 1)
        bmodes = [('hdsentinel', _('HDSentinel (Original-Werte)')), ('smartctl', _('smartctl (eigene Auswertung, nur lesend)'))]
        bcombo = Gtk.DropDown.new_from_strings([m[1] for m in bmodes])
        bcombo.set_selected([m[0] for m in bmodes].index(self.conf.get('backend', 'hdsentinel')))
        g.attach(bcombo, 1, 4, 1, 1)
        hint = Gtk.Label(xalign=0, wrap=True, label=_(i18n.key('HDSentinel ist nicht installiert bzw.')))
        hint.add_css_class('warnhint')
        g.attach(hint, 0, 5, 2, 1)
        vrow = Gtk.Box(spacing=10)
        vlabel = Gtk.Label(xalign=0, hexpand=True,
                           label=_('Installierte HDSentinel-Version: ') + (self.hds_version() if self.hds_available() else '–'))
        vbtn = Gtk.Button(label=_('Auf neuere Version prüfen'))
        vrow.append(vlabel)
        vrow.append(vbtn)
        g.attach(vrow, 0, 6, 2, 1)

        def check_update(*a):
            vbtn.set_sensitive(False)
            win.close()
            self.check_hds_update()
        vbtn.connect('clicked', check_update)

        def hds_ok_for(text):
            return bool(self.runner.binary(dict(self.conf, binary=text.strip())))

        def upd_hint(*a):
            hint.set_visible(bmodes[bcombo.get_selected()][0] == 'hdsentinel' and not hds_ok_for(path.get_text()))
        upd_hint()
        bcombo.connect('notify::selected', upd_hint)
        path.connect('changed', upd_hint)
        bb = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        c = Gtk.Button(label=_('Abbrechen'))
        o = Gtk.Button(label=_('Speichern'))
        o.add_css_class('suggested-action')
        bb.append(c)
        bb.append(o)
        g.attach(bb, 0, 7, 2, 1)
        c.connect('clicked', lambda *a: win.close())

        def save(*a):
            self.conf['binary'] = path.get_text().strip()
            self.conf['dev_mode'] = modes[combo.get_selected()][0]
            self.conf['dev_list'] = devs.get_text().strip()
            self.conf['interval'] = int(spin.get_value())
            self.conf['backend'] = bmodes[bcombo.get_selected()][0]
            missing = self.conf['backend'] == 'hdsentinel' and not self.hds_available()
            if missing:
                self.conf['backend'] = 'smartctl'
            save_json(CONF_FILE, self.conf)
            self.update_hds_availability()
            self.lookup_action('autorefresh').set_state(GLib.Variant('b', bool(self.conf['interval'])))
            self.lookup_action('backend').set_state(GLib.Variant('s', self.conf['backend']))
            self.sync_src_buttons()
            self.apply_timer()
            win.close()
            if missing:
                self.error(_('HDSentinel nicht verfügbar'), _(i18n.key('HDSentinel ist nicht installiert bzw.')))
            self.refresh()
        o.connect('clicked', save)
        win.present()

    def help_dialog(self):
        txt = _(i18n.key('JSDriveProbe liest die S.M.A.R.T.')).format(hist=HIST_FILE)
        self.error(_('Hilfe'), txt)

    def hds_version(self):
        """Version der HDSentinel-Konsolenversion (-h braucht keine Root-Rechte)."""
        binp = self.runner.binary(self.conf)
        if not binp:
            return _('nicht gefunden')
        try:
            r = subprocess.run([binp, '-h'], capture_output=True, timeout=10, cwd=tempfile.gettempdir())
            line = hdsparse.decode(r.stdout).strip().splitlines()[0]
            m = re.search(r'(\d+\.\d+\w*(?:\.\d+)?)', line)
            return m.group(1) if m else line
        except Exception:
            return _('unbekannt')

    def smartctl_version(self):
        sc = smartbackend.smartctl_path()
        if not sc:
            return _('nicht gefunden')
        try:
            r = subprocess.run([sc, '--version'], capture_output=True, timeout=10)
            m = re.search(r'smartctl\s+(\S+)', hdsparse.decode(r.stdout))
            return m.group(1) if m else _('unbekannt')
        except Exception:
            return _('unbekannt')

    def about(self):
        active = 'smartctl' if self.smart_mode() else 'HDSentinel'
        if self.offline:
            active = _('Report-Datei')
        dlg = Gtk.AboutDialog(transient_for=self, modal=True)
        dlg.set_program_name(meta.NAME)
        dlg.set_version(f'{meta.VERSION} ({meta.RELEASE_DATE})')
        dlg.set_logo_icon_name('jsdriveprobe')
        dlg.set_copyright(f'© {meta.YEAR} {meta.AUTHOR}')
        dlg.set_license_type(Gtk.License.GPL_3_0)
        dlg.set_website(meta.PROJECT_URL)
        dlg.set_website_label(meta.PROJECT_URL.replace('https://', ''))
        dlg.set_authors([meta.AUTHOR])
        dlg.set_comments(_(i18n.key('Laufwerksüberwachung für Linux')).format(
            active=active, hds=self.hds_version(), sc=self.smartctl_version(), url=meta.HDSENTINEL_URL))
        dlg.present()


class App(Gtk.Application):
    def __init__(self, offline=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.offline = offline

    def do_startup(self):
        Gtk.Application.do_startup(self)
        disp = Gdk.Display.get_default()
        if disp:  # Icon auch ohne Installation finden
            Gtk.IconTheme.get_for_display(disp).add_search_path(os.path.join(ROOT, 'packaging', 'icons'))

    def do_activate(self):
        win = MainWindow(self, self.offline)
        self.set_menubar(win.menubar())
        win.set_show_menubar(True)
        win.present()

    def switch_language(self, old, lang):
        """Fenster in der neuen Sprache neu aufbauen (sudo-Passwort bleibt erhalten)."""
        old.conf['lang'] = lang
        save_json(CONF_FILE, old.conf)
        i18n.set_lang(lang)
        win = MainWindow(self, old.offline, runner=old.runner, skip_record=True)
        self.set_menubar(win.menubar())
        win.set_show_menubar(True)
        win.present()
        old.destroy()
        return False


def main():
    args = sys.argv[1:]
    if '--version' in args or '-V' in args:
        print(f'{meta.NAME} {meta.VERSION} ({meta.RELEASE_DATE})')
        return
    if '--help' in args or '-h' in args:
        print(f'{meta.NAME} {meta.VERSION} ({meta.RELEASE_DATE}) - {meta.PROJECT_URL}\n\n'
              f'Aufruf: {meta.CMD} [--file REPORT.txt] [--version]\n'
              '  --file REPORT.txt   gespeicherten Bericht offline anzeigen')
        return
    if Gdk.Display.get_default() is None:
        sys.stderr.write(
            f'{meta.NAME}: keine grafische Oberfläche erreichbar / no graphical display available.\n'
            'Das Programm muss in der Desktop-Sitzung des angemeldeten Benutzers gestartet werden (nicht per su/ssh '
            'aus einer fremden Sitzung).\n'
            'Start it inside the desktop session of the logged-in user (not via su/ssh from another session).\n')
        sys.exit(1)
    msg = meta.gtk_message(Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version())
    if msg:
        sys.stderr.write(msg + '\n')
        try:  # auch ohne Terminal (Start aus dem Menue) sichtbar machen
            def _show(app):
                d = Gtk.MessageDialog(application=app, modal=True, message_type=Gtk.MessageType.ERROR,
                                      buttons=Gtk.ButtonsType.CLOSE, text=meta.NAME, secondary_text=msg)
                d.connect('response', lambda *a: app.quit())
                d.present()
            capp = Gtk.Application(application_id=meta.APP_ID)
            capp.connect('activate', _show)
            capp.run([sys.argv[0]])
        except Exception:
            pass
        sys.exit(1)
    offline = None
    if '--file' in args:
        try:
            offline = args[args.index('--file') + 1]
        except IndexError:
            sys.exit('--file benoetigt einen Dateinamen')
    _migrate()
    sys.exit(App(offline).run([sys.argv[0]]))


if __name__ == '__main__':
    main()
