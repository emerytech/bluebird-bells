# BlueBird Bells — Claude Instructions

> **This file governs how you work, not what you build.**
> Read it fully at the start of every session before touching any code.

---

## ⛔ CRITICAL CONSTRAINT — READ BEFORE ANYTHING ELSE

**Every scheduled bell rings exactly once, on time, or leaves a visible failure. No bell rings that nobody scheduled or pressed.**

A school runs its day on these bells. A silent miss leaves students in the wrong place; a
repeated or surprise bell moves a whole building. Errors must reach the screen and history,
never just a log.

**Treat every violation as a zero-tolerance bug.** If you are ever unsure whether code
respects this, STOP and ask before writing or executing it.

---

## 1. Startup Sequence (run at the start of EVERY session)

1. Read `docs/memory/`, `docs/ROADMAP.md` and `docs/BUILD_LOG.md`.
2. Read the existing source you are about to touch.
3. Identify how that area keeps the exactly-once rule.
4. State a one-paragraph plan. Wait for confirmation if it is architecturally ambiguous.

## 2. Memory Files

`docs/memory/`: ARCHITECTURE, CONVENTIONS, DEPENDENCIES, DECISIONS (append-only),
KNOWN_ISSUES (KI-### registry). Update them as part of the work.

## 3. Exactly-once Rules — never violate

1. Scheduled bells ring only through `Engine.tick` → `Store.claim` → the job queue.
2. The claim is written before sound plays. The `one_ring_per_slot` unique index stays.
3. Only a `missed` claim may be replaced.
4. Every claimed row ends in a final status. A player error is `failed`, never `rang`.
5. A bell more than `GRACE` late is never rung.
6. A fresh install rings nothing until a schedule is assigned.
7. The browser never triggers scheduled bells; it only displays them.
8. Code that breaks these rules gets a high-impact KI entry and is flagged, not copied.

## 4. Hard Constraints — Never Violate

- **Scheduler to audio is the critical path.** Web errors must not stop it.
- Auth changes never ship without tests for allowed and denied paths.
- Migrations are append-only in `store.MIGRATIONS`. Never edit or renumber one.
- No credentials in source.
- Never rename or remove API response fields; only add.
- Python standard library only, compatible with Python 3.9+ syntax.
- Routine bells only. No emergency or lockdown alerting here.

## 5. Stack and Key Files

Python stdlib, SQLite, vanilla JS, systemd, ALSA. See `docs/memory/ARCHITECTURE.md`.

## 6. Testing Requirements

| Area | Required |
|------|----------|
| `engine.py`, `schedule.py`, `store.py` | `python3 -m unittest`, plus a test for the new case |
| Schema change | Test upgrading an older database |
| Auth or a new route | Add to the DESK or PIN list in `tests/test_bells.py` |
| Screen change | Check in a browser, including the lost-contact banner |
| `deploy/` | shellcheck, then install on a real Debian machine |

## 7. Living Build Documents

`docs/ROADMAP.md` (Completed / In Progress / Planned / Backlog) and `docs/BUILD_LOG.md`
(append-only, one entry per session, including an exactly-once verification note).

## 8. Before Writing Any Code

- [ ] Read memory, build log, roadmap and the files in the area
- [ ] Section 3 rules still hold
- [ ] No new dependency or pattern without recording it

## 9. After Completing Work

1. Update BUILD_LOG, ROADMAP and memory files.
2. At a milestone with a durable artifact, stash it under project `bluebird-bells` (see `/stash`).
3. State what is done, what is next, and open edge cases.

## 10. Roadmap Intake

Dedupe against ROADMAP and KNOWN_ISSUES, then add a structured Planned entry.
