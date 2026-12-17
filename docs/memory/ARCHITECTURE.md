# Architecture

- `bells/schedule.py`: validation and "which bells apply today" (override, calendar, weekday). Pure.
- `bells/store.py`: SQLite: config document with version, daily overrides and mutes, ring history, PIN hash.
- `bells/engine.py`: tick thread (every 0.2 s) claims due bells; worker thread plays them in order.
- `bells/audio.py`: sound library (WAV, mono, 48 kHz) and the `aplay` wrapper.
- `bells/web.py`: JSON API and static files. Loopback gets desk buttons; everything else needs a PIN.
- `bells/static/`: front-office screen and settings.
- `deploy/`: Debian installer, scheduler service with watchdog, cage + Chromium kiosk service.
- `deploy/bluebird-update`: root updater. Settings writes `update-request`, a systemd path unit starts it, and
  it reports through `/var/lib/bluebird-update/status.json`. `bluebird-recover` undoes an interrupted update at boot.

A tick handles bells in `(last_tick, now]`. `last_tick` is saved, so a restart knows what it missed.
