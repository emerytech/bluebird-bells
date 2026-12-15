# BlueBird Bells

School bell scheduler for a small Linux PC. A background service plays bells out of the
audio jack into the intercom (built for a Valcom analog input). A full-screen page gives
the front office a clock, the next bell, and buttons to ring, change or mute today.

Routine bells only. This is not an emergency or lockdown alert system.

## Install on a blank PC

Use the USB installer: [step-by-step Dell guide](docs/INSTALL_DELL.md).

## Install on existing Debian (13 or newer, minimal install, no desktop)

    sudo deploy/install.sh

Then:

1. Open Settings on the screen and create a PIN.
2. Under Sound output, choose the sound card and volume. Start low.
   Without a screen, use `sudo bluebird-bells set-pin` and `sudo bluebird-bells audio`.
3. Set the time zone: `sudo timedatectl set-timezone America/Chicago`.
4. In Settings, edit the sample schedules and assign one to each weekday.
   **No bell rings until a weekday or date has a schedule.**
5. In the BIOS, turn on "AC Power Recovery" so the PC starts after an outage.

Files are mono and play on both channels. Wire one channel only; never join left and right.

`sudo bluebird-bells status` shows whether everything is healthy. To update, run the installer
again from a newer copy; schedules and settings are kept.

## Who can do what

| | On the bell computer | From another computer |
|---|---|---|
| See clock and schedule | yes | yes |
| Ring, stop, change or mute today | yes | PIN |
| Settings | PIN | PIN |

Network access is off by default. `BELLS_HOST=0.0.0.0` turns it on over plain HTTP, so
use it only on a trusted VLAN or through a VPN such as Tailscale.

## Behavior worth knowing

- A bell up to 30 seconds late (a quick restart) still rings. Later than that it is logged
  as missed and shown in red, not rung at the wrong time.
- "Rang" means the audio player finished without error. It cannot prove the PA was heard.
- Mute and "Change today" expire at midnight.
- `GET /healthz` returns 503 with reasons when something is wrong, for monitoring.

## Backup

Stop the service and copy `/var/lib/bluebird-bells`, which holds schedules, history and sounds.

## Develop

    python3 -m unittest
    python3 -m bells set-pin && python3 -m bells serve    # http://localhost:8420

Python standard library only.
