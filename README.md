# JSDriveProbe

A graphical drive health monitor for Linux (GTK 4). It shows health, temperature, power-on time,
S.M.A.R.T. tables, a history chart and partitions for all internal and USB drives, including
USB-attached SATA and NVMe drives.

Two data sources, switchable with one click:

* **HDSentinel** (optional) – the original values of the free Linux console edition of
  [Hard Disk Sentinel](https://www.hdsentinel.com/hard_disk_sentinel_linux.php) (optional, not included - see below).
* **Own analysis** – based on `smartctl` (smartmontools). Health values are *calculated from the values read*;
  additional findings that HDSentinel does not report are highlighted with a recommendation.

German and English user interface (HDSentinel's own messages stay in English).

> **Status: early test version (0.3.0).** Feedback and reports for unsupported drives are welcome.
>
> JSDriveProbe is an independent, unofficial project. It is not affiliated with H.D.S. Hungary.
> Health percentages of the own analysis are a heuristic and **no substitute for backups**.

## Screenshots

![Overview of a healthy NVMe drive](docs/screenshot-nvme-en.png)
![Additional findings with recommendations](docs/screenshot-findings-en.png)
![S.M.A.R.T. table with highlighted rows](docs/screenshot-smart-en.png)

*(Demo data. Try it yourself: `jsdp --file docs/demo/demo_en.txt`)*

## Requirements

Python 3, **GTK 4.10 or newer** with PyGObject and pycairo, `smartmontools`, `sudo`.
GTK 4.10 is included in e.g. Debian 13, Ubuntu 24.04, Linux Mint 22 and Fedora 39+ (not in Ubuntu 22.04 / Linux Mint 21).

```bash
# Debian / Ubuntu / Linux Mint
sudo apt install python3-gi gir1.2-gtk-4.0 python3-gi-cairo smartmontools
# Fedora
sudo dnf install python3-gobject gtk4 python3-cairo smartmontools
```

## Optional: HDSentinel

JSDriveProbe is fully functional without HDSentinel (own analysis based on `smartctl`). If you want to compare with the
original values, download the free Linux console edition from the vendor:
<https://www.hdsentinel.com/hard_disk_sentinel_linux.php> (or let JSDriveProbe do it: *Help → Download HDSentinel* downloads the ZIP on request, unpacks it to `~/.local/share/jsdriveprobe/hdsentinel/` and remembers the path; no root needed, sudo password is then asked when required).
It is **not** part of this package and has its own license.

```bash
chmod +x HDSentinel
sudo install -o root -g root -m 755 HDSentinel /usr/local/sbin/HDSentinel   # found automatically
```

(The path can also be set under *File → Settings*. For password-free use via sudo the file must be root-owned and
not writable by users, as installed above; otherwise the program asks for your sudo password.)
Without HDSentinel the button *HDSentinel values* is greyed out.

## Install

```bash
sudo ./install.sh                      # installs to /opt/jsdriveprobe, command: jsdp
sudo ./install.sh --sudo-user alice    # optional: no password prompts for user "alice"
```

Without `--sudo-user` the program asks for your sudo password once per session (kept in memory only).
You can also run it without installing: `./jsdp`.

Remove with `sudo ./uninstall.sh`.

## Usage

```bash
jsdp                      # start
jsdp --file report.txt    # show a saved HDSentinel-format report offline
jsdp --version
```

Top right: switch the data source (**HDSentinel / Own values**) and the language (**DE / EN**).
File menu → Settings: HDSentinel path, device selection (`-dev/-devs/-onlydevs/-nodevs`), refresh interval.
With the HDSentinel source you can also set the acoustic level (AAM) of supported drives.

USB sticks and memory cards usually report no S.M.A.R.T. values. They are listed with their basic data (no health value, a
controller "OK" would be meaningless). On the *Overview* tab a **read test** reads the whole device once (read-only, needs sudo)
and reports read errors and speed. It does not detect write errors or counterfeit capacities.

## Security notes

* Everything privileged runs through `sudo`. The own analysis uses the read-only helper
  `/usr/local/sbin/jsdp-smart-probe`, which only accepts `/dev/sdX` / `/dev/nvmeX` and a whitelist of smartctl device types.
* The sudoers rule created by `--sudo-user` allows only that helper and, if a root-owned `/usr/local/sbin/HDSentinel` exists, exactly `HDSentinel -dump`.
  Programs allowed via sudo must be root-owned and not writable by users – the installer takes care of that.
* Nothing is sent over the network. Settings are stored in `~/.config/jsdriveprobe`, the temperature/health
  history in `~/.local/share/jsdriveprobe`.

## Tested hardware

NVMe (internal), SATA SSD/HDD, USB-SATA bridges (SAT), JMicron, Realtek-based NVMe enclosures (Sabrent), a Toshiba USB drive.
Reports for unsupported drives are welcome – please open an issue and attach `smartctl -x -j` output.

## License

GPL-3.0-or-later, © 2026 Joern Schlichting. See [LICENSE](LICENSE).
HDSentinel is a separate proprietary program by its vendor and is not distributed with JSDriveProbe.
smartmontools is GPL-2.0-or-later and is used as an external program.
