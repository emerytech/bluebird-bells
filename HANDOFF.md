# BlueBird Bells — handoff brief (2026-12-18)

You are taking over development of BlueBird Bells from another agent. This file tells you where
things stand, what is proven, what is not, and what to build next. Read `CLAUDE.md` first: it is
the working constitution for this repo and applies to you as written, whatever agent you are.

## What this is

A school bell scheduler that replaces Bell Commander (Windows-only) for Northeast Nodaway R-V.
It runs on one bare-metal Dell micro PC with Debian 13, plays bells out the 3.5 mm jack into a
Valcom intercom (jack → RJ45 → Ethernet cable as analog audio → 66 block), and shows a
full-screen page the front office controls by touch, mouse or keyboard.

- Repo: `emerytech/bluebird-bells`, **public**, branch `main`, no LICENSE file.
- Stack: Python standard library only (3.9+ syntax), SQLite, vanilla JS, systemd, ALSA
  (`aplay`/`amixer`), cage + Chromium kiosk. No pip or npm dependencies. Keep it that way.

## The one rule

Every scheduled bell rings exactly once, on time, or leaves a visible failure. Nothing
unscheduled rings. Claims are never rolled back. Any change near the scheduler, claims, audio
or the updater must say in `docs/BUILD_LOG.md` how it keeps this true.

## State right now

Latest commit `a4372a3`, version **0.2.2**, published as the latest GitHub release. Working
tree is clean apart from this file.

| Version | What it added |
|---|---|
| 0.1.0 | USB installer, kiosk, PIN, schedules, calendar |
| 0.2.0 | Sound check, main-screen volume, bundled school sounds, signed updater with rollback |
| 0.2.1 | Full touch control: on-screen keyboard, PIN pad, pickers, in-app confirmations |
| 0.2.2 | Schedule templates; first one is Northeast Nodaway R-V (`bells/templates.py`) |

The Dell was installed with 0.1.0 and rings. The owner now holds a verified 0.2.2 installer USB
and intends to reinstall. Whether that has happened yet is unknown: ask.

### Proven

- 33 unit tests pass: `python3 -m unittest discover -s tests`.
- Updater under systemd in a Debian 13 container: offline USB update, tampered file refused,
  broken version rolled back, power cut mid-install recovered at boot, online check against
  GitHub releases.
- Touch layer with simulated touch events in a desktop browser.
- NEN template in a desktop browser: next bell matched Bell Commander.

### Not proven (do not claim otherwise)

- 0.2.x on the real Dell, and the 0.2.2 image booting at all (KI-001).
- Touch on a real touchscreen under cage (KI-006).
- The Valcom feed: level, hum, which input.
- Secure Boot enforced.
- Kiosk display restarting during an update.

## Where things are

- `bells/engine.py` scheduler and claims · `bells/schedule.py` pure schedule logic and validation
  · `bells/store.py` SQLite with append-only `MIGRATIONS` · `bells/audio.py` sounds, cards, player
  · `bells/web.py` HTTP API · `bells/templates.py` ready-made schedules
  · `bells/static/` the whole UI (`h()` builds nodes; no innerHTML).
- `deploy/install.sh` installer and updater payload · `deploy/bluebird-update` root updater
  · `deploy/make-update.sh` builds signed update files · `deploy/usb/build.sh` builds the ISO (Docker).
- `docs/INSTALL_DELL.md` install, update and release steps · `docs/ROADMAP.md`
  · `docs/BUILD_LOG.md` · `docs/memory/` architecture, conventions, decisions, known issues.

Access model: requests from loopback with a localhost Host get the desk buttons without a PIN;
everything else needs the PIN; every non-GET needs the `X-Bells: 1` header.

## Release procedure

1. Raise `VERSION` in `bells/__init__.py`, rewrite `deploy/NOTES.txt`.
2. Run the tests and stop if they are not `OK`.
3. `deploy/make-update.sh` (signs with the owner's key, see below).
4. Commit, push, then `gh release create vX.Y.Z dist/bluebird-bells.bbu --notes-file deploy/NOTES.txt --latest`.
5. Download the release back and check its signature with `deploy/update-key.pem`.

Installed PCs pull `releases/latest/download/bluebird-bells.bbu`. Ask the owner before each
push and each release; approval for one does not cover the next.

## Hard limits

- **Never publish** `dist/bluebird-bells-update.tar.gz` or any locally built ISO. They contain
  third-party sound files (Bell Commander's arpeggio, a holiday clip). `bells/sounds/*` is
  gitignored for the same reason. The signed `.bbu` carries no sounds: check before uploading.
- **The signing key** is kept on the owner's Mac, outside this repo. `deploy/make-update.sh` finds it.
  It never goes in git, a brief, a log or a chat. Without it no installed PC accepts an update.
- **The repo is public.** No credentials, no PINs, nothing about the district beyond the bell
  times already in `bells/templates.py`.
- **Do not change Bell Commander**, the school's current bell system. It was read once, read-only, and stays
  the school's live system until the Dell has rung a full day correctly. Never let both feed
  the PA at once.
- Flashing a USB stick and anything on the Dell needs the owner's hands and password. Give
  them exact commands; do not guess at disk names.
- `docs/memory/DECISIONS.md` and `BUILD_LOG.md` are append-only. Migrations are append-only.

## What to build next

The owner asked for two things. Neither is started, and the open questions are theirs to answer.

### 1. WiFi

Bells do not need the network to ring; it only feeds clock sync, updates and the remote
Settings page. So WiFi cannot break ringing, but a long outage lets the clock drift.

- Image currently brings up wired only (`systemd-networkd`, `20-wired.network` in
  `deploy/usb/Dockerfile`). Add WiFi firmware and a WiFi service (iwd or wpa_supplicant).
- Settings > Network: scan, pick a network, type the password on the on-screen keyboard, show
  signal and connection state. Wired stays preferred when plugged in.
- The web process runs as user `bells`, so use the updater's pattern: a request file, a
  `.path` unit, a root helper, a status file. Never store the WiFi password where the web
  user can read it back.
- New packages mean delivery by a new image, or an online update while the PC is on wired.
- Open questions: is NEN's WiFi a shared password (WPA2/WPA3), or username login (802.1X) or
  a captive portal? Does the Dell have a WiFi card? Start with shared-password networks.
- Cannot be tested in Docker. Say so, and get it onto real hardware before calling it done.

### 2. Licensing, tied to BlueBird Alerts

BlueBird Alerts (a separate repo, ask the owner where; it has its own
constitution and other agents working in it) already has per-tenant entitlements and license
grants. The proposal on the table, not yet agreed:

- Activation code from BlueBird admin; the PC receives a signed license file and checks it
  offline, using the same Ed25519 approach as the updater.
- **An expired or unreachable license must never stop bells.** That would break the one rule.
  A lapse may only lock extras: online updates, templates, remote management.
- Open questions for the owner: stay public or go private (private means a new update host,
  because PCs pull from public GitHub releases today); price per building, per district, or
  bundled with Alerts; which features are paid.
- Work in the Alerts repo must be coordinated. Check the branch before any git operation
  there and do not touch work that is not yours.

### Also open

- Bells in the NEN template are all labelled "Bell"; Bell Commander has no labels.
- "Normal Day Bells" ends 3:06 PM while the other schedules end 3:10 PM, and it has no
  11:45 bell. Copied as-is; the owner has not confirmed it is intended.
- Calendar exceptions were not copied from Bell Commander.
- KI-002 remote access is plain HTTP. KI-007 adding a sound at the bell PC needs the file window.
- Roadmap: Windows/Mac/iOS/Android, a wiring guide for the audio-to-RJ45 adapter, HTTPS, zones.
  The owner's order was Linux flawless first.

## How the owner works

- Wants short, plain status. Report what was actually run and what was not; never round up
  "tested in a container" to "works".
- Tests gate every push. One earlier push went out with a failing test; do not repeat it.
- Ask before commit, push, release, or anything that erases a disk.
