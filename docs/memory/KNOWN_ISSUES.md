# Known Issues

**KI-001 — Not yet run on real hardware** · Impact: high · Found: 2026-12-15 · Status: open
Installer, kiosk, USB audio, crash, reboot and power-cut recovery pass in a Debian 13 arm64 virtual
machine. The actual mini PC (x86), its graphics and the Valcom feed still need a supervised test.
2026-12-17: installed on the owner's Dell and rings after choosing the sound card by hand. Still open for
the Valcom feed, a Secure Boot check and a trial run beside the old bells.

**KI-002 — Remote access is plain HTTP** · Impact: medium · Found: 2026-12-15 · Status: open
The PIN crosses the network unencrypted. Off by default; use a trusted VLAN or VPN.

**KI-003 — Cannot confirm the PA was heard** · Impact: medium · Found: 2026-12-15 · Status: open
"Rang" means the player exited cleanly. An unplugged cable is invisible to the software.

**KI-004 — Kiosk display crashes on Debian 12** · Impact: low · Found: 2026-12-15 · Status: fixed (Debian 13 required)
cage 0.1.4 segfaults in the test VM. Debian 13 ships 0.2.0, which works.

**KI-005 — Black screen on first install** · Impact: high · Found: 2026-12-15 · Status: fixed
polkit was installed while D-Bus ran with old config, so the display could not claim the monitor until
a reboot. The installer now reloads D-Bus and restarts polkit. cage also needs `xwayland` present.
