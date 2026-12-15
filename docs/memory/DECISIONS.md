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
