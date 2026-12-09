# Security policy

JSDriveProbe runs privileged helper programs through `sudo`, so security reports are taken seriously.

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Use GitHub's private reporting instead:
**Security → Report a vulnerability** on <https://github.com/joering14542/JSDriveProbe/security>.

Please include what you found, how to reproduce it, and your system (distribution, version of JSDriveProbe).
This is a hobby project; I will answer as soon as I can.

## Scope notes

* `helper/jsdp-smart-probe` is meant to be allowed via sudo (NOPASSWD). It validates the device name and the
  smartctl device type and only runs `smartctl -x -j`. Reports about bypassing this validation are especially welcome.
* The optional sudoers rule written by `install.sh --sudo-user` must only reference root-owned,
  non-user-writable programs. The installer checks this for HDSentinel.
* The sudo password is kept in memory only and is never written to disk.
