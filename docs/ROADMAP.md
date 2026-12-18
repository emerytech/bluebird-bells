# Roadmap

## ✅ Completed
- **v0.1 core**: scheduler, audio, front-office screen, settings, installer.
- **USB installer** for a blank Intel PC.
- **Sound check, main-screen volume, bundled school sounds.**
- **Touch control**: on-screen keyboard, PIN pad, time, date and list pickers (KI-006 for the hardware check).
- **Schedule templates**: add ready-made schedules from Settings; first one is Northeast Nodaway R-V.
- **Updater in Settings**: signed files from USB, or online once hosting is chosen, with automatic rollback.

## 🔨 In Progress
- **Hardware trial** (priority high, KI-001): install on the mini PC, test into the Valcom after hours,
  then run beside the old bells with output disconnected and compare history.

## 📋 Planned
- **Cross-platform install** (priority medium, risk high, depends_on: Linux hardware trial complete).
  Windows and macOS: run the full scheduler as a background service with a native installer.
  iOS and Android: control app for a bell computer first. Phones and tablets suspend background
  apps, so using one as the bell player itself needs a feasibility check against the
  exactly-once rule before it is promised.
  Affects: audio player, service wrapper, clock check, installers, remote access (KI-002).
- **Audio wiring guide** (priority medium, risk low, depends_on: Valcom model and input confirmed).
  Easy illustrated steps: audio output to RJ45 adapter, dedicated cable run, punch down on a 66 block
  into an existing manual bell or intercom system. Covers pinout, mono, isolation, level setting,
  testing, rollback, and never connecting the audio cable to a network switch.
  Relay-triggered bells are a separate case and need a relay output the app does not have yet.

## 💡 Backlog
- HTTPS for remote access (KI-002).
- Per-zone bells, if the Valcom model supports zone selection.
