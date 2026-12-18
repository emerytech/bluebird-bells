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

## 2026-12-17 — Sound check and main-screen volume
**What was done:** first real Dell install succeeded, but sound needed a card chosen by hand. Added a guided
sound check after the first PIN, a warning until a card is chosen, main-screen volume, "Use for all bells",
bundled school sounds, and an update package.
**Files created/modified:** bells/audio.py, engine.py, web.py, static/, tests, deploy/make-update.sh, docs.
**Migrations added:** none.
**Exactly-once verification:** claims and timing unchanged. Trying a card affects that one test only. Volume
cannot be set to silent from the front desk, and a volume of 0 now shows a warning.
**Left off at:** arpeggio bundled, USB image rebuilt (not boot-tested), update tested over v0.1.0 in a container.
**Known issues / follow-ups:** KI-001. The update package has not been run on the Dell yet.

## 2026-12-17 — Updater (0.2.0)
**What was done:** signed updates from Settings. Fixed a test that read this computer's own bundled sounds.
**Files created/modified:** deploy/bluebird-update and units, install.sh, make-update.sh, web.py, app.js, tests.
**Migrations added:** none.
**Exactly-once verification:** the restart waits for two minutes without a bell, and claims are never rolled back.
Tested under systemd in a Debian 13 container: by-hand 0.1.0 upgrade, offline update, tampered file refused,
broken version rolled back, power cut mid-install recovered at boot.
**Left off at:** ready for the Dell. The kiosk restart during an update was not part of the container test.
**Follow-ups:** choose where online updates are hosted. KI-001.

## 2026-12-17 — Touch control (0.2.1)
**What was done:** on-screen keyboard and PIN pad, touch pickers for lists, times and dates, in-app questions
instead of browser pop-ups, larger slider and buttons, pinch and swipe-back turned off in the kiosk.
**Files created/modified:** bells/static/, deploy/bluebird-kiosk.service, docs.
**Migrations added:** none.
**Exactly-once verification:** screen only. No scheduler, claim or audio code changed.
**Left off at:** tested with simulated touch in a desktop browser; not yet on a touchscreen (KI-006).
**Known issues / follow-ups:** KI-006, KI-007.

## 2026-12-18 — Schedule templates (0.2.2)
**What was done:** Settings > "Add from a template" adds ready-made schedules to the draft and can set the normal
week. First template: Northeast Nodaway R-V, four day schedules read from its Bell Commander web page
(Normal Day Bells Mon to Fri, Career Day, Holidays, Dismissal bells only).
**Files created/modified:** bells/templates.py (new), web.py (config answer lists templates), app.js, tests.
**Migrations added:** none.
**Exactly-once verification:** a template only changes the draft; it goes through the same validate and save as
hand edits, and nothing rings until Save. No scheduler, claim or audio code changed.
**Left off at:** 33 tests pass; checked in a desktop browser. Not yet on the Dell.
**Known issues / follow-ups:** bells are all labelled "Bell" (Bell Commander has no labels). Calendar exceptions
were not copied. A sound the PC lacks falls back to the Ring now sound, with a message.
