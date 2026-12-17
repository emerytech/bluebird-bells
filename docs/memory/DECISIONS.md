# Decisions

## 2026-12-15 — Linux app instead of Bell Commander
Bell Commander lists Windows only, and the owner wants no Windows.

## 2026-12-15 — Standard library only
The box should run for years untouched, so there is nothing to update or break.

## 2026-12-15 — Scheduler separate from the screen
Closing or crashing the browser cannot stop bells.

## 2026-12-15 — Late bells are missed after 30 seconds
A bell at the wrong time is worse than a logged miss.

## 2026-12-15 — Desk buttons need no PIN on the bell computer
Front-office speed matters and the counter is staffed. Remote use needs the PIN.

## 2026-12-15 — Linux first, other platforms later
Owner wants Windows, macOS, iOS and Android eventually, but only after Linux is fully working.

## 2026-12-15 — Debian 13 is the supported system
Tested end to end there. Debian 12's display package crashes (KI-004).

## 2026-12-15 — USB installer copies a finished system
The stick carries the whole system instead of driving Debian's installer. It installs offline, every PC
gets the same tested build, and old sticks keep working. Nothing is erased until ERASE is typed.

## 2026-12-17 — Front-desk volume stops at 10%
Staff can change volume without a PIN, but silence must be deliberate and visible, which is Mute today.

## 2026-12-17 — School sounds are bundled from a folder outside git
Recorded bell sounds, such as Bell Commander's, belong to their makers. The school adds its own copy at build time.

## 2026-12-17 — Updates are signed, started by a person, and undo themselves
The web service has no root rights; it only leaves a request file. A root service checks the Ed25519
signature, waits for a gap between bells, and restores the old version on failure or power loss. The database
is never rolled back, because that could ring a bell twice. Migrations must therefore stay readable by the
previous version.

## 2026-12-17 — Public repo, updates from GitHub releases
Installed PCs can then fetch updates without a login. Trust comes from the signature, not the download site.
