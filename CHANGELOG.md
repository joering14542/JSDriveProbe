# Changelog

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
