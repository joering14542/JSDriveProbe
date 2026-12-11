# SPDX-License-Identifier: GPL-3.0-or-later
"""Einfache Uebersetzung: Quelltexte sind Deutsch, EN ist die englische Entsprechung.
_(text) liefert je nach Sprache den deutschen Originaltext oder die Uebersetzung."""

LANG = 'de'

BACKUP_EN = 'Back up important data now. '

# Empfehlungen des smartctl-Backends (englisch), Schluessel wie in smartbackend.ADVICE
EN_ADVICE = {
    5: BACKUP_EN + 'The drive has replaced defective areas with spares. Monitor the value: if it stays stable '
       'this is tolerable; if it keeps rising, replace the drive.',
    196: BACKUP_EN + 'Frequent reallocation of defective sectors. Monitor the value and replace the drive if it '
         'keeps rising.',
    197: BACKUP_EN + 'Unstable sectors are waiting to be reallocated. If the value does not return to 0 on its own '
         'or keeps rising, replace the drive soon.',
    198: BACKUP_EN + 'Uncorrectable sectors were found during the offline scan. Plan a replacement.',
    184: BACKUP_EN + 'Error in the internal data path (cache/controller). Replace the drive.',
    187: 'Read errors that the drive could not correct were reported. Back up important data and monitor the '
         'value (compare again in a few days). With some manufacturers it also rises after unclean unplugging or '
         'a power failure; what matters is whether it keeps growing. If it does, replace the drive. For USB '
         'operation also check cable/adapter.',
    199: 'Transfer errors between drive and connector, usually cable, plug or USB adapter and not the disk itself. '
         'Try another cable or port. The counter does not decrease, but it should not keep rising after the fix.',
    'wear': BACKUP_EN + 'A wear/spare value has reached its threshold. Replace the drive soon.',
    'critical_warning': BACKUP_EN + 'The controller reports a warning (bits: 1 spare low, 2 temperature, '
                        '3 reliability, 4 read-only, 5 volatile memory backup). Replace the drive or check the '
                        'manufacturer tool.',
    'media': BACKUP_EN + 'The controller detected data integrity errors. Replace the drive.',
    'errlog': 'Entries in the error log are often harmless on NVMe (e.g. invalid commands). Only critical if media '
              'errors or warnings occur at the same time. Details: nvme error-log /dev/nvmeX.',
    'temptime': 'The drive was above its warning threshold. Check cooling (airflow, heatsink, thermal pad) and '
                'watch the temperature on the "Temperature" tab.',
    'ataerr': 'The drive has logged errors. Details: smartctl -l error /dev/sdX. Old entries are usually harmless; '
              'for new entries back up your data and keep watching the drive.',
    'failed': BACKUP_EN + 'The drive itself reports that it is failing. Back up and replace it immediately.',
}

EN = {
    # --- Statusanzeigen / Allgemein
    'Noch keine Messwerte - Aktualisieren / Auto-Aktualisierung nutzen':
        'No measurements yet - refresh / use auto refresh',
    'Programm gestartet.': 'Program started.',
    'Datenquelle: ': 'Data source: ',
    'Bereit.': 'Ready.',
    # --- Menues
    'Report-Datei laden …': 'Load report file …',
    'Einstellungen …': 'Settings …',
    'Beenden': 'Quit',
    'Datei': 'File',
    'Aktualisieren': 'Refresh',
    'Akustik-Management …': 'Acoustic management …',
    'Laufwerk': 'Drive',
    'Automatisch aktualisieren': 'Auto refresh',
    'Ansicht': 'View',
    'Als Text speichern (TXT) …': 'Save as text (TXT) …',
    'Als HTML speichern …': 'Save as HTML …',
    'Als MHT speichern …': 'Save as MHT …',
    'Als XML speichern …': 'Save as XML …',
    'Bericht': 'Report',
    'Aufrufparameter / Hilfe': 'Command-line options / Help',
    'Info': 'About',
    'Hilfe': 'Help',
    # --- Werkzeugleiste
    'Aktualisieren (F5)': 'Refresh (F5)',
    'Report-Datei laden': 'Load report file',
    'Bericht als Text speichern': 'Save report as text',
    'Akustik-Management': 'Acoustic management',
    'Einstellungen': 'Settings',
    'Datenquelle:': 'Data source:',
    'HDSentinel-Werte': 'HDSentinel values',
    'Werte und Bewertung von HDSentinel': 'Values and assessment from HDSentinel',
    'Eigene Werte': 'Own values',
    'Eigene Auswertung auf Basis von smartctl (mit zusätzlichen Hinweisen)':
        'Own analysis based on smartctl (with additional notes)',
    'Sprache': 'Language',
    # --- Reiter / Beschriftungen
    'Übersicht': 'Overview',
    'Temperatur': 'Temperature',
    'Information': 'Information',
    'Protokoll': 'Log',
    'Leistung:': 'Performance:',
    'Gesundheit:': 'Health:',
    'Aktuelle Temperatur:': 'Current temperature:',
    'Max. Temperatur (Lebensdauer):': 'Max. temperature (lifetime):',
    'Gesundheit (%) im Verlauf': 'Health (%) over time',
    'Durchschnitt (heute):': 'Average (today):',
    'Maximum (heute):': 'Maximum (today):',
    'Maximum (gesamte Lebensdauer):': 'Maximum (entire lifespan):',
    'Maximum (je gemessen):': 'Maximum (ever measured):',
    'Minimum (je gemessen):': 'Minimum (ever measured):',
    'Temperaturverlauf (°C)': 'Temperature history (°C)',
    'Betriebszeit:': 'Power on time:',
    'Geschätzte Restlebensdauer:': 'Estimated remaining lifetime:',
    'Gesamtschreibmenge:': 'Lifetime writes:',
    'Schnittstelle:': 'Interface:',
    'Seriennummer:': 'Serial number:',
    'Gerät:': 'Device:',
    'Kapazität:': 'Capacity:',
    'Allgemein': 'General',
    '  Keine Partitionsdaten': '  No partition data',
    'Frei: ': 'Free: ',
    'Keine Statusmeldung verfügbar.': 'No status message available.',
    '{n} Laufwerk(e)': '{n} drive(s)',
    '⚠ {n} Hinweis(e) – siehe Übersicht': '⚠ {n} note(s) – see Overview',
    '⚠ Zusätzliche Auffälligkeiten (eigene Auswertung, bitte beachten):\n':
        '⚠ Additional findings (own analysis, please note):\n',
    'Empfehlung: ': 'Recommendation: ',
    # --- Temperaturtext
    'Für dieses Laufwerk ist keine Temperaturinformation verfügbar.':
        'No temperature information is available for this drive.',
    'Die Temperatur ist in Ordnung.': 'The temperature is fine.',
    'Die Temperatur ist erhöht. Auf ausreichende Kühlung achten.':
        'The temperature is elevated. Make sure cooling is adequate.',
    'Die Temperatur ist zu hoch! Kühlung prüfen.': 'The temperature is too high! Check cooling.',
    '\nWarnschwelle: {w}   Kritische Schwelle: {c}': '\nWarning threshold: {w}   Critical threshold: {c}',
    # --- S.M.A.R.T.-Tabelle
    'Nr.': 'No.', 'Attribut': 'Attribute', 'Schw.': 'Thr.', 'Wert': 'Value', 'Daten': 'Data',
    'Schwelle': 'Threshold',
    # --- Authentifizierung / Meldungen
    'HDSentinel benötigt Administratorrechte (sudo).': 'HDSentinel needs administrator rights (sudo).',
    'Passwort erforderlich': 'Password required',
    '\nBitte das sudo-Passwort eingeben:': '\nPlease enter the sudo password:',
    'Abbrechen': 'Cancel',
    'Prüfe …': 'Checking …',
    'sudo-Authentifizierung erfolgreich.': 'sudo authentication successful.',
    'Falsches Passwort oder keine sudo-Berechtigung.': 'Wrong password or no sudo permission.',
    'Abgebrochen.': 'Cancelled.',
    'smartctl nicht gefunden': 'smartctl not found',
    'Bitte das Paket smartmontools installieren.': 'Please install the smartmontools package.',
    'Lese Laufwerksdaten (smartctl) …': 'Reading drive data (smartctl) …',
    'smartctl lieferte keine auswertbaren Laufwerksdaten.': 'smartctl returned no usable drive data.',
    'HDSentinel nicht gefunden': 'HDSentinel not found',
    'Bitte unter Datei → Einstellungen den Pfad zur Datei HDSentinel angeben.':
        'Please enter the path to the HDSentinel file under File → Settings.',
    'Lese Laufwerksdaten (HDSentinel) …': 'Reading drive data (HDSentinel) …',
    'Ausführung: ': 'Running: ',
    'Keine Laufwerksdaten erhalten (Rückgabecode {rc}).': 'No drive data received (return code {rc}).',
    'Fehler beim Lesen der Laufwerksdaten.': 'Error reading drive data.',
    'Keine Laufwerksdaten': 'No drive data',
    'Keine Ausgabe von HDSentinel.': 'No output from HDSentinel.',
    'Datei nicht lesbar': 'File not readable',
    'Report-Datei geladen: ': 'Report file loaded: ',
    'Status zuletzt aktualisiert: {stamp}  |  {n} Laufwerk(e)  |  Datenquelle: ':
        'Status last updated: {stamp}  |  {n} drive(s)  |  Data source: ',
    '{n} Laufwerk(e) erkannt.': '{n} drive(s) detected.',
    'Datei': 'File',
    'Report-Datei': 'Report file',
    'unbekannt': 'unknown',
    'nicht gefunden': 'not found',
    # --- Berichte
    'HDSentinel-Report (Text) laden': 'Load HDSentinel report (text)',
    'Textberichte (*.txt)': 'Text reports (*.txt)',
    'Alle Dateien': 'All files',
    'Nicht möglich': 'Not possible',
    'Im Offline-Modus (Report-Datei) kann kein neuer Bericht erzeugt werden.':
        'In offline mode (report file) no new report can be created.',
    'Mit dem smartctl-Backend ist nur der Textbericht (TXT) verfügbar. HTML, MHT und XML erzeugt nur HDSentinel.':
        'With the smartctl backend only the text report (TXT) is available. Only HDSentinel creates HTML, MHT '
        'and XML.',
    'Bericht speichern (TXT)': 'Save report (TXT)',
    'Bericht speichern ({fmt})': 'Save report ({fmt})',
    'Bericht gespeichert: ': 'Report saved: ',
    'Speichern fehlgeschlagen': 'Saving failed',
    'Pfad unter Einstellungen angeben.': 'Specify the path under Settings.',
    'Erzeuge Bericht …': 'Creating report …',
    'Bericht: ': 'Report: ',
    'Bericht FEHLGESCHLAGEN': 'Report FAILED',
    'Bericht konnte nicht erzeugt werden.': 'Report could not be created.',
    'Bericht fehlgeschlagen': 'Report failed',
    'Keine Datei erzeugt.': 'No file created.',
    # --- AAM
    'Das Setzen des Akustik-Levels ist nur mit dem HDSentinel-Backend (Einstellungen) möglich. '
    'Das smartctl-Backend arbeitet nur lesend.':
        'Setting the acoustic level is only possible with the HDSentinel backend (Settings). The smartctl '
        'backend is read-only.',
    'Akustik-Management (AAM)': 'Acoustic management (AAM)',
    'Laufwerk {n}: {model} ({dev})': 'Drive {n}: {model} ({dev})',
    'Für dieses Laufwerk wurden keine AAM-Informationen gemeldet.': 'No AAM information was reported for this drive.',
    'Neuer Level (80h = leise … FEh = schnell/laut):': 'New level (80h = quiet … FEh = fast/loud):',
    'Leise': 'Quiet', 'Ausgewogen': 'Balanced', 'Laut': 'Loud',
    'Auf ALLE Laufwerke anwenden': 'Apply to ALL drives',
    'Schließen': 'Close', 'Anwenden': 'Apply',
    'Nur im Online-Modus mit gefundenem HDSentinel möglich.': 'Only possible in online mode with HDSentinel found.',
    'Wird gesetzt …': 'Applying …',
    'Fertig (Code {rc})': 'Done (code {rc})',
    # --- Einstellungen
    'Pfad zu HDSentinel:': 'Path to HDSentinel:',
    'Geräteauswahl:': 'Device selection:',
    'Standard (automatisch)': 'Default (automatic)',
    '-dev  nur dieses Gerät': '-dev  only this device',
    '-devs  zusätzliche Geräte': '-devs  additional devices',
    '-onlydevs  nur diese Geräte': '-onlydevs  only these devices',
    '-nodevs  Geräte ausschließen': '-nodevs  exclude devices',
    'Geräteliste (z.B. /dev/sda,/dev/sdb):': 'Device list (e.g. /dev/sda,/dev/sdb):',
    'Auto-Aktualisierung (Sekunden, 0 = aus):': 'Auto refresh (seconds, 0 = off):',
    'Datenquelle (Backend):': 'Data source (backend):',
    'HDSentinel (Original-Werte)': 'HDSentinel (original values)',
    'smartctl (eigene Auswertung, nur lesend)': 'smartctl (own analysis, read-only)',
    'Speichern': 'Save',
    # --- Hilfe / Info
    'JSDriveProbe liest die S.M.A.R.T.-Werte aller Laufwerke (auch an USB-Adaptern) mit smartctl aus, '
    'nur lesend, und berechnet daraus Gesundheit und Leistung. Auffälligkeiten werden mit ⚠ markiert und '
    'mit einer Empfehlung versehen. Die Schaltfläche „Eigene Werte“ zeigt diese Auswertung.\n\n'
    'Berichte: „Bericht als Text speichern“ legt die Werte in einer Textdatei ab; mit  --file report.txt  '
    'oder dem Ordner-Symbol lässt sie sich später offline ansehen.\n\n'
    'USB-Sticks und Speicherkarten melden meist keine S.M.A.R.T.-Werte. Sie werden trotzdem mit Stammdaten '
    'angezeigt (ohne Gesundheitswert); ein Lesetest liest sie einmal komplett und meldet Lesefehler und Geschwindigkeit.\n\n'
    'Optional: HDSentinel\n'
    'Ist die kostenlose Linux-Konsolenversion von HDSentinel installiert, kann zusätzlich „HDSentinel-Werte“ '
    'gewählt werden. Dann ruft das Programm auf:\n\n'
    '  HDSentinel -dump            Daten lesen (Aktualisieren)\n'
    '  HDSentinel -r Datei [-html|-mht|-xml]   Bericht speichern\n'
    '  HDSentinel -dev / -devs / -onlydevs / -nodevs   Geräteauswahl\n'
    '  HDSentinel -setaam Nr|ALL 80..FE|QUIET|LOUD     Akustik setzen\n\n'
    'Ohne HDSentinel bleiben diese Funktionen ausgegraut; Download: Hilfe → HDSentinel herunterladen.\n\n'
    'Administratorrechte werden über sudo angefordert; das Passwort wird nur im Arbeitsspeicher gehalten.\n\n'
    'Temperatur- und Gesundheitsverlauf werden bei jeder Aktualisierung in {hist} gesammelt.':
        'JSDriveProbe reads the S.M.A.R.T. values of all drives (also on USB adapters) with smartctl, '
        'read-only, and calculates health and performance from them. Findings are marked with ⚠ and come '
        'with a recommendation. The button "Own values" shows this analysis.\n\n'
        'Reports: "Save report as text" stores the values in a text file; with  --file report.txt  '
        'or the folder icon it can be viewed offline later.\n\n'
        'USB sticks and memory cards usually report no S.M.A.R.T. values. They are still listed with their basic '
        'data (without a health value); a read test reads them completely once and reports read errors and speed.\n\n'
        'Optional: HDSentinel\n'
        'If the free Linux console edition of HDSentinel is installed, "HDSentinel values" can be selected '
        'as well. The program then calls:\n\n'
        '  HDSentinel -dump            read data (refresh)\n'
        '  HDSentinel -r file [-html|-mht|-xml]   save report\n'
        '  HDSentinel -dev / -devs / -onlydevs / -nodevs   device selection\n'
        '  HDSentinel -setaam no|ALL 80..FE|QUIET|LOUD     set acoustics\n\n'
        'Without HDSentinel these functions stay greyed out; download: Help → Download HDSentinel.\n\n'
        'Administrator rights are requested via sudo; the password is only kept in memory.\n\n'
        'Temperature and health history are collected on every refresh in {hist}.',
    'Laufwerksüberwachung für Linux (S.M.A.R.T.) mit smartctl und optional HDSentinel.\n\n'
    'Aktive Datenquelle: {active}\n'
    'HDSentinel-Version: {hds}\n'
    'smartctl-Version: {sc}\n\n'
    'HDSentinel ist ein Produkt von H.D.S. Hungary und für Linux kostenlos ({url}). '
    'JSDriveProbe ist inoffiziell und nicht mit dem Hersteller verbunden.\n\n'
    'Die Gesundheitswerte der eigenen Auswertung werden auf Basis der ausgelesenen Werte berechnet '
    'und ersetzen keine Datensicherung. Das Programm wird ohne jede Gewährleistung bereitgestellt.':
        'Drive monitoring for Linux (S.M.A.R.T.) using smartctl and optionally HDSentinel.\n\n'
        'Active data source: {active}\n'
        'HDSentinel version: {hds}\n'
        'smartctl version: {sc}\n\n'
        'HDSentinel is a product of H.D.S. Hungary and free for Linux ({url}). '
        'JSDriveProbe is unofficial and not affiliated with the vendor.\n\n'
        'The health values of the own analysis are calculated from the values read and are no substitute '
        'for a backup. This program comes with ABSOLUTELY NO WARRANTY.',
    # --- smartctl-Backend: Statustexte
    'Der Zustand der SSD ist': 'The status of the SSD is',
    'Der Zustand des Laufwerks ist': 'The status of the drive is',
    'PERFEKT. Es wurden keine problematischen oder schwachen Sektoren gefunden.':
        'PERFECT. No problematic or weak sectors were found.',
    'GUT. Es gibt leichte Auffälligkeiten, aber keine unmittelbare Gefahr.':
        'GOOD. There are minor anomalies, but no immediate danger.',
    'MÄSSIG. Es treten Probleme auf, die beobachtet werden sollten.':
        'FAIR. Problems are occurring that should be monitored.',
    'SCHLECHT. Es besteht erhöhte Ausfallgefahr.': 'POOR. There is an increased risk of failure.',
    'KRITISCH. Es droht ein Ausfall.': 'CRITICAL. Failure is imminent.',
    'Keine Maßnahmen erforderlich.': 'No actions needed.',
    'Maßnahme: Daten regelmäßig sichern und das Laufwerk beobachten.':
        'Action: Back up data regularly and monitor the drive.',
    'Maßnahme: Daten umgehend sichern, Ersatz einplanen.': 'Action: Back up data immediately and plan a replacement.',
    'Maßnahme: Daten sofort sichern und das Laufwerk ersetzen.': 'Action: Back up data now and replace the drive.',
    'Maßnahme: Keine dringende Maßnahme nötig, bitte aber die zusätzlichen Hinweise beachten.':
        'Action: No urgent action needed, but please note the additional findings.',
    'Gesundheit und Leistung wurden auf Basis der ausgelesenen Werte berechnet (smartctl-Backend): ':
        'Health and performance were calculated from the values read (smartctl backend): ',
    'Hinweis:': 'Note:',
    ' – Empfehlung: ': ' – Recommendation: ',
    'S.M.A.R.T. Gesamtstatus FAILED': 'S.M.A.R.T. overall status FAILED',
    'Rohwert {r} (fließt in die Bewertung ein)': 'raw value {r} (included in the assessment)',
    'Rohwert {r}': 'raw value {r}',
    'Wert {v} unter/gleich Schwelle {t} (fließt in die Bewertung ein)':
        'value {v} at or below threshold {t} (included in the assessment)',
    '{x} (fließt in die Bewertung ein)': '{x} (included in the assessment)',
    'ATA-Fehlerprotokoll enthält {n} Eintrag/Einträge': 'ATA error log contains {n} entry/entries',
    'S.M.A.R.T.-Gesamtstatus des Laufwerks: FAILED': 'Overall S.M.A.R.T. status of the drive: FAILED',
    ' (eigene Auswertung)': ' (own analysis)',
}


def set_lang(lang):
    global LANG
    LANG = 'en' if lang == 'en' else 'de'


def _(s):
    return EN.get(s, s) if LANG == 'en' else s


def key(prefix):
    """Schluessel (deutscher Originaltext) eines laengeren Eintrags ueber seinen Anfang."""
    return next(k for k in EN if k.startswith(prefix))

EN['S.M.A.R.T. Gesamtstatus'] = 'S.M.A.R.T. overall status'


_WORDS_DE = {'Excellent': 'Ausgezeichnet', 'Good': 'Gut', 'Fair': 'Mäßig', 'Poor': 'Schlecht', 'Critical': 'Kritisch'}


def loc(v):
    """Zeit-/Bewertungsangaben aus HDSentinel (immer englisch) in der GUI-Sprache anzeigen."""
    import re
    if LANG != 'de' or not v:
        return v
    v = _WORDS_DE.get(v, v)
    v = re.sub(r'more than (\d+) days', r'mehr als \1 Tage', v)
    v = re.sub(r'(\d+) days?, (\d+) hours?', r'\1 Tage, \2 Stunden', v)
    v = re.sub(r'(\d+) days?', r'\1 Tage', v)
    v = re.sub(r'(\d+) hours?', r'\1 Stunden', v)
    return v

EN.update({'Fehler {e}': 'error {e}', 'erkannt mit Typ "{t}" ({m})': 'detected with type "{t}" ({m})',
           'unbrauchbar': 'unusable', 'Laufwerke (lsblk): ': 'Drives (lsblk): '})


EN.update({
    'HDSentinel ist nicht installiert (optional). Download: Hilfe → HDSentinel herunterladen':
        'HDSentinel is not installed (optional). Download: Help → Download HDSentinel',
    'HDSentinel herunterladen': 'Download HDSentinel',
    'HDSentinel ist optional': 'HDSentinel is optional',
    'Zur Download-Seite': 'Open download page',
    'Schließen': 'Close',
    'Fehler': 'Error',
    'JSDriveProbe arbeitet auch ohne HDSentinel mit der eigenen smartctl-Auswertung. '
    'Wenn du zusätzlich die Original-Werte von HDSentinel vergleichen möchtest, kannst du die kostenlose '
    'Linux-Konsolenversion von der offiziellen Seite laden:\n\n{url}\n\n'
    'Am besten legst du die Datei nach /usr/local/sbin/HDSentinel (Eigentümer root); '
    'sie wird dann automatisch gefunden. Der Pfad kann auch unter Datei → Einstellungen angegeben werden.':
        'JSDriveProbe also works without HDSentinel, using its own smartctl analysis. '
        'If you also want to compare the original HDSentinel values, you can download the free '
        'Linux console edition from the official page:\n\n{url}\n\n'
        'Best put the file at /usr/local/sbin/HDSentinel (owner root); it will then be found automatically. '
        'You can also set the path under File → Settings.',
    'Bitte unter Datei → Einstellungen den Pfad zur Datei HDSentinel angeben oder '
    'HDSentinel über Hilfe → HDSentinel herunterladen beziehen.':
        'Please enter the path to the HDSentinel file under File → Settings or get HDSentinel via '
        'Help → Download HDSentinel.',
})

EN['HDSentinel nicht mehr gefunden – Umschaltung auf eigene Werte.'] = 'HDSentinel no longer found – switching to own values.'

EN.update({
    'HDSentinel ist nicht installiert bzw. der Pfad ist ungültig – es bleibt bei „Eigene Werte“. '
    'Download: Hilfe → HDSentinel herunterladen':
        'HDSentinel is not installed or the path is invalid – "Own values" stays active. '
        'Download: Help → Download HDSentinel',
    'HDSentinel nicht verfügbar': 'HDSentinel not available',
})

EN.update({
    'Gespeicherten Bericht (Text) laden': 'Load saved report (text)',
    'Gespeicherten Bericht ansehen (offline)': 'View saved report (offline)',
})


EN.update({
    'HDSentinel herunterladen und einrichten': 'Download and set up HDSentinel',
    'Herunterladen und einrichten': 'Download and set up',
    'Abbrechen': 'Cancel',
    'HDSentinel wird heruntergeladen …': 'Downloading HDSentinel …',
    'HDSentinel-Download fehlgeschlagen: ': 'HDSentinel download failed: ',
    'HDSentinel eingerichtet: ': 'HDSentinel set up: ',
    'HDSentinel eingerichtet': 'HDSentinel set up',
    'Download fehlgeschlagen': 'Download failed',
    'Für diese Prozessorarchitektur gibt es keine automatische Einrichtung. '
    'Bitte die passende Version von der Download-Seite laden.':
        'There is no automatic setup for this processor architecture. '
        'Please download the matching version from the download page.',
    'JSDriveProbe lädt die Linux-Konsolenversion von HDSentinel von der Herstellerseite (hdsentinel.com, '
    'siehe {url}), entpackt sie nach\n\n{dest}\n\nund trägt den Pfad in den Einstellungen ein. '
    'Dafür sind keine Administratorrechte nötig. HDSentinel ist ein Produkt von H.D.S. und nicht Teil von '
    'JSDriveProbe; es gelten die Bedingungen des Herstellers.':
        'JSDriveProbe downloads the Linux console edition of HDSentinel from the vendor\'s site '
        '(hdsentinel.com, see {url}), unpacks it to\n\n{dest}\n\nand stores the path in the settings. '
        'No administrator rights are needed for this. HDSentinel is a product of H.D.S. and not part of '
        'JSDriveProbe; the vendor\'s terms apply.',
    'Der Download oder das Einrichten ist fehlgeschlagen:\n\n{err}\n\n'
    'Du kannst die Datei auch manuell von {url} laden.':
        'The download or setup failed:\n\n{err}\n\nYou can also download the file manually from {url}.',
    'HDSentinel wurde geladen und eingerichtet:\n\n{path}\n\nQuelle: {url}\n\n'
    'Der Pfad ist gespeichert; „HDSentinel-Werte“ ist jetzt wählbar. Bei dieser Datei fragt das Programm '
    'für Administratorrechte nach dem sudo-Passwort. Ohne Passwortabfrage: Datei nach '
    '/usr/local/sbin/HDSentinel kopieren (Eigentümer root) und  install.sh --sudo-user  ausführen.':
        'HDSentinel was downloaded and set up:\n\n{path}\n\nSource: {url}\n\n'
        'The path is saved; "HDSentinel values" can now be selected. For this file the program asks for the '
        'sudo password when administrator rights are needed. Without a password prompt: copy the file to '
        '/usr/local/sbin/HDSentinel (owner root) and run  install.sh --sudo-user.',
})


EN.update({
    'Installierte HDSentinel-Version: ': 'Installed HDSentinel version: ',
    'Auf neuere Version prüfen': 'Check for newer version',
    'Suche nach neuerer HDSentinel-Version …': 'Looking for a newer HDSentinel version …',
    'Update-Prüfung fehlgeschlagen': 'Update check failed',
    'Die Herstellerseite konnte nicht ausgewertet werden:\n\n{err}\n\nSeite: {url}':
        'The vendor page could not be evaluated:\n\n{err}\n\nPage: {url}',
    'HDSentinel ist aktuell': 'HDSentinel is up to date',
    'Installiert: {a}\nNeueste Version auf der Herstellerseite: {b}':
        'Installed: {a}\nLatest version on the vendor page: {b}',
    'Neuere HDSentinel-Version verfügbar': 'Newer HDSentinel version available',
    'Installiert: {a}\nVerfügbar: {b}\n\nQuelle: {url}\n\nDie neue Version wird nach {dest} geladen und dort '
    'als Pfad eingetragen; die bisherige Datei bleibt unangetastet.':
        'Installed: {a}\nAvailable: {b}\n\nSource: {url}\n\nThe new version is downloaded to {dest} and '
        'set as the path; the existing file is left untouched.',
})

EN['Das Lesen der Laufwerksdaten benötigt Administratorrechte (sudo).'] = 'Reading the drive data needs administrator rights (sudo).'


EN.update({
    'keine S.M.A.R.T.-Werte, wird mit Stammdaten aufgeführt': 'no S.M.A.R.T. values, listed with basic data only',
    'Unbekanntes Gerät': 'Unknown device',
    'Dieses Gerät meldet keine S.M.A.R.T.-Werte (typisch für USB-Sticks und Speicherkarten). '
    'Eine Gesundheitsbewertung ist deshalb nicht möglich.':
        'This device reports no S.M.A.R.T. values (typical for USB sticks and memory cards). '
        'A health assessment is therefore not possible.',
    'Ein „OK“ des Controllers sagt bei solchen Geräten nichts über die Flash-Zellen aus. '
    'Mit dem Lesetest unten kann das Gerät einmal komplett gelesen werden (nur lesend).':
        'An "OK" from the controller says nothing about the flash cells on such devices. '
        'The read test below reads the whole device once (read-only).',
    'Lesetest (nur lesend)': 'Read test (read-only)',
    'Liest das Gerät einmal komplett und meldet Lesefehler und Geschwindigkeit. Es wird nichts geschrieben; '
    'die Daten auf dem Gerät bleiben unverändert. Das dauert je nach Größe und Geschwindigkeit einige Minuten '
    'bis Stunden. Administratorrechte (sudo) sind nötig.':
        'Reads the whole device once and reports read errors and speed. Nothing is written; the data on the '
        'device stays unchanged. Depending on size and speed this takes minutes to hours. Administrator rights '
        '(sudo) are required.',
    'Lesetest starten': 'Start read test',
    'keine Werte': 'no values',
    'keine S.M.A.R.T.-Werte': 'no S.M.A.R.T. values',
    'Lesetest läuft – Aktualisierung pausiert.': 'Read test running – refresh paused.',
    'Lesetest': 'Read test',
    'Dieses Gerät kann nicht getestet werden.': 'This device cannot be tested.',
    'Lesetest läuft …': 'Read test running …',
    'Lesetest gestartet: ': 'Read test started: ',
    'Lesetest fehlgeschlagen: ': 'Read test failed: ',
    'Gelesen: {b:.2f} GB von {t:.2f} GB in {s:.0f} s  |  Ø {a:.1f} MB/s':
        'Read: {b:.2f} GB of {t:.2f} GB in {s:.0f} s  |  avg {a:.1f} MB/s',
    '  |  langsamste Phase {m:.1f} MB/s': '  |  slowest phase {m:.1f} MB/s',
    'Abgebrochen. ': 'Cancelled. ',
    '⚠ {n} Lesefehler! Der Datenträger ist beschädigt oder defekt – wichtige Daten jetzt sichern '
    'und das Gerät ersetzen.':
        '⚠ {n} read error(s)! The device is damaged or defective – back up important data now and replace it.',
    'Keine Lesefehler gefunden. Hinweis: Der Test prüft nur das Lesen; Schreibfehler oder gefälschte '
    'Kapazitäten (Fake-Sticks) erkennt er nicht.':
        'No read errors found. Note: the test only checks reading; it does not detect write errors or '
        'fake capacities (counterfeit sticks).',
    'Der Test endete vorzeitig (Rückgabecode {rc}); das Ergebnis ist unvollständig.':
        'The test ended early (return code {rc}); the result is incomplete.',
    'Lesetest beendet: ': 'Read test finished: ',
})
