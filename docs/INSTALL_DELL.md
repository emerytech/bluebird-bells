# Install BlueBird Bells on a Dell Micro PC

**This erases the disk in the PC, including Windows.** Copy off anything you need first.

You need: the Dell, a USB stick (2 GB or more, also erased), monitor, USB keyboard and mouse,
a network cable, and the USB audio adapter.

## 1. Make the USB stick

On any computer, open [balenaEtcher](https://etcher.balena.io), choose `bluebird-bells.iso`,
choose the USB stick, and click Flash. Ignore any message afterward offering to format the stick.

## 2. Set up the Dell BIOS

Turn the PC on and tap **F2**. Names vary a little by model.

- **Storage (SATA/NVMe Operation): AHCI/NVMe**, not "RAID On". Setup cannot see the disk in RAID mode.
- **AC Recovery: Power On**, so it starts by itself after an outage.
- **Deep Sleep Control: Disabled**, and turn off any Auto Off schedule.
- **Boot mode: UEFI.** Secure Boot can stay on.

Save and exit.

## 3. Install

1. Plug in the USB stick, keyboard, monitor and network cable.
2. Turn the PC on, tap **F12**, and choose the USB stick under UEFI.
3. Follow the screens: pick the disk, time zone, and a password for IT. Type `ERASE` to start.
4. When it says it is installed, press Enter and pull out the stick. The bell screen opens by itself.

## 4. First-time setup, on the screen

1. Plug in the USB audio adapter. Click **Settings** and create a PIN.
2. The **sound check** opens by itself. Play the test, try each sound card until you hear it, then confirm.
   The check can be repeated from Settings.
3. After hours, connect the adapter to the PA line and use **Test on PA**. Match the old bells with the
   volume control on the main screen.
4. Edit the schedules, pick one for each weekday, add holidays, and click **Save changes**.

Nothing rings until a weekday or date has a schedule.

## If something goes wrong

| Problem | Fix |
|---|---|
| "No internal disk was found" | Change storage from RAID On to AHCI in the BIOS |
| USB stick is not in the F12 menu | Try another USB port, or write the stick again |
| Screen stays black after the USB menu | Choose the second menu entry |
| Clock warning will not go away | Check the network cable. The school firewall must allow time sync (NTP, UDP 123) |
| Forgot the PIN | Press Ctrl+Alt+F2, log in as `admin`, run `sudo bluebird-bells set-pin`. Ctrl+Alt+F1 returns |
| Red message about the sound card | Plug the USB adapter back in |

Debian security updates install automatically when the PC is online. BlueBird Bells itself does not.

## Use the school's own bell sound

Upload a WAV or MP3 under Settings, Sounds, then click **Use for all bells**. To have it there from the
start, put the file in `bells/sounds/` before building the installer or the update. Those files stay out of git.

## Updates

**Settings, Updates** installs new versions. Schedules, PIN, sounds and history are kept.

Open **Settings**, scroll to **Updates**, click **Check for updates**, then **Install**. It looks online at the
latest GitHub release. Without internet, first plug in a normal USB stick with the `.bbu` file on it.

It waits until no bell is due for two minutes, then the screen restarts. If the new version does not start,
or the power goes out partway, the old version comes back by itself and the screen says so. Files not signed
with the BlueBird Bells key are refused. No network is needed unless an update adds a system package.

Nothing installs without someone clicking Install. To turn off online checks, empty `BELLS_UPDATE_URL` in
`/etc/bluebird-bells.env`.

### One time only: PCs on version 0.1.0

Those have no Updates section. Do this outside school hours with the PC online.

1. Copy `dist/bluebird-bells-update.tar.gz` to a normal USB stick and plug it into the PC.
2. Press **Ctrl+Alt+F2**, log in as `admin`, and run `lsblk` to find the stick (often `sda1`).
3. Run these, with the name you found:

       sudo mount /dev/sda1 /mnt
       mkdir -p ~/bells-update && tar xzf /mnt/bluebird-bells-update.tar.gz -C ~/bells-update
       sudo umount /mnt
       sudo sh ~/bells-update/deploy/install.sh

4. Press **Ctrl+Alt+F1** to return to the bell screen.

### Make an update

Raise `VERSION` in `bells/__init__.py`, rewrite `deploy/NOTES.txt`, run the tests, then `deploy/make-update.sh`.
It signs with `~/.config/bluebird-bells/update-signing.pem`. Keep a backup of that key somewhere safe and
private: without it, installed PCs cannot accept new updates, and anyone who has it can make one.

Publish it as the latest GitHub release, under the fixed name PCs look for:

    gh release create vVERSION dist/bluebird-bells.bbu --notes-file deploy/NOTES.txt

Never publish `bluebird-bells-update.tar.gz` or an ISO built with the school's own sounds in `bells/sounds/`.

## Build the image

`deploy/usb/build.sh` writes `dist/bluebird-bells.iso`. It needs Docker.
