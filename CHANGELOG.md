# Changelog

## 0.3.0 – 2026-12-11
- Drives without S.M.A.R.T. (typically USB sticks and memory cards) are now listed with basic data (vendor, model, serial, size) and
  an explicit note instead of being silently omitted. No health value is shown (a controller "OK" would be meaningless).
- New read-only read test for such devices (Overview tab): reads the whole device once with `dd`, reports read errors and speed, can be cancelled.

## 0.2.3 – 2026-12-09
- Password dialog text now matches the active data source; the "HDSentinel is optional" hint no longer appears on top of it.
- Clear bilingual message when no graphical display is reachable (e.g. started via su/ssh from another session).
- Fix: with a password-free sudo rule for the helper present (`--sudo-user`), a later-installed HDSentinel (e.g. in the user folder)
  failed with "sudo: a password is required" instead of asking for the password. The sudo check now looks at the rule that really
  matches the command (`sudo -ll`), and a late "password required" error from sudo opens the password dialog and retries.

## 0.2.2 – 2026-12-09
- *Help → Download HDSentinel* now offers to download the matching HDSentinel ZIP (x64 / armv8) from hdsentinel.com on request,
  unpacks it to `~/.local/share/jsdriveprobe/hdsentinel/` (executable, no root needed) and stores the path automatically.
- Settings dialog shows the installed HDSentinel version and has a button "Check for newer version" (only on click, no automatic request); offers to download it if newer.
- The path in the settings accepts a folder, `~`, and quotes.

## 0.2.1 – 2026-12-09
- Clear bilingual message instead of a crash when GTK is older than 4.10 (documented in the README).
- Added SECURITY.md and CONTRIBUTING.md, screenshots and demo reports (`docs/demo/`).

## 0.2.0 – 2026-12-09
- First public test release (early version, feedback and drive reports welcome).
- Two data sources, switchable at runtime: HDSentinel (Linux console edition)
  (optional, not bundled; download link in the program) and own analysis based on `smartctl` (incl. USB bridges: SAT, JMicron, Realtek/ASMedia NVMe).
- Highlighting of extra findings with recommendations (own analysis).
- German / English user interface.
- Offline view of saved reports (`jsdp --file report.txt`).
