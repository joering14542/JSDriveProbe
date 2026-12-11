# JSDriveProbe

Grafische Laufwerksüberwachung für Linux (GTK 4): Gesundheit, Temperatur, Betriebszeit, S.M.A.R.T.-Tabellen,
Verlaufsdiagramm und Partitionen für interne und USB-Laufwerke (auch SATA und NVMe am USB-Adapter).

Zwei Datenquellen, per Knopfdruck umschaltbar:

* **HDSentinel** (optional) – Originalwerte der kostenlosen Linux-Konsolenversion von
  [Hard Disk Sentinel](https://www.hdsentinel.com/hard_disk_sentinel_linux.php) (optional, wird nicht mitgeliefert).
* **Eigene Werte** – auf Basis von `smartctl`. Die Gesundheit wird *auf Basis der ausgelesenen Werte berechnet*;
  zusätzliche Auffälligkeiten, die HDSentinel nicht meldet, werden hervorgehoben und mit einer Empfehlung versehen.

> **Status: frühe Testversion (0.3.0).** Rückmeldungen und Berichte zu nicht erkannten Laufwerken sind willkommen.
>
> JSDriveProbe ist ein unabhängiges, inoffizielles Projekt und nicht mit H.D.S. Hungary verbunden.
> Die berechneten Prozentwerte sind eine Heuristik und **kein Ersatz für Datensicherung**.

HDSentinel ist nicht Teil des Pakets: Die kostenlose Linux-Konsolenversion lädt man bei Bedarf von der Seite des Herstellers (Menü *Hilfe → HDSentinel herunterladen*) und legt sie nach `/usr/local/sbin/HDSentinel`. Ohne sie ist die Schaltfläche *HDSentinel-Werte* ausgegraut; alles andere funktioniert.

## Screenshots

![Übersicht einer gesunden NVMe](docs/screenshot-nvme-de.png)
![Zusätzliche Auffälligkeiten mit Empfehlungen](docs/screenshot-findings-de.png)
![S.M.A.R.T.-Tabelle mit hervorgehobenen Zeilen](docs/screenshot-smart-de.png)

*(Demo-Daten. Zum Ausprobieren: `jsdp --file docs/demo/demo_de.txt`)*

Voraussetzung: **GTK 4.10 oder neuer** (z. B. Debian 13, Ubuntu 24.04, Linux Mint 22, Fedora 39+; nicht Ubuntu 22.04 / Linux Mint 21).

Installation, Bedienung und Sicherheitshinweise: siehe [README.md](README.md) (Englisch).
Kurzfassung: `sudo ./install.sh` (optional `--sudo-user NAME` für Betrieb ohne Passwortabfrage), Start mit `jsdp`.

Lizenz: GPL-3.0-or-later, © 2026 Joern Schlichting.

USB-Sticks und Speicherkarten melden meist keine S.M.A.R.T.-Werte. Sie werden trotzdem mit Stammdaten angezeigt (ohne Gesundheitswert,
denn ein „OK“ des Controllers wäre wertlos). Auf der Karte *Übersicht* liest ein **Lesetest** das Gerät einmal komplett (nur lesend, sudo nötig)
und meldet Lesefehler und Geschwindigkeit. Schreibfehler oder gefälschte Kapazitäten erkennt er nicht.
