# Build Log

## 2026-12-15 — First version
**What was done:** constitution, scheduler, audio, web API, front-office screen, Debian installer, tests.
**Migrations added:** 1, initial schema.
**Exactly-once verification:** tests cover repeats, restarts, outages, clock jumps, mute, overrides,
player failure, and manual/scheduled overlap.
**Left off at:** ready for a hardware trial.
**Follow-ups:** KI-001.

## 2026-12-15 — Linux hardening
**What was done:** full install tested in a Debian 13 VM with a virtual monitor, mouse and USB sound card.
Fixed the black kiosk screen, missing xwayland, banner pushing buttons off screen and clock overflow.
Added sound card detection, the `bluebird-bells` setup command and browser lockdown. Watchdog now 10 s.
**Migrations added:** none.
**Exactly-once verification:** in the VM, one ring each after kill -9, a frozen process, and a power cut
before the bell. An unplugged sound card gave a visible failure and recovered when plugged back in.
**Left off at:** ready for the real mini PC.
**Follow-ups:** KI-001. Cross-platform install and the wiring guide are on the roadmap.

## 2026-12-15 — USB installer for bare metal
**What was done:** bootable installer image (Debian 13 amd64 with BlueBird Bells preloaded), Dell guide,
and on-screen PIN, sound card and volume setup. Tested on an emulated UEFI PC with an NVMe disk.
Kiosk now allows Ctrl+Alt+F2 so IT can log in.
**Migrations added:** none. New settings use the kv table.
**Exactly-once verification:** scheduling unchanged. Bells do not run while booted from the USB stick.
**Left off at:** ready to flash and try on the real Dell.
**Follow-ups:** KI-001.
