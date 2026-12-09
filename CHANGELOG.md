# Changelog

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
