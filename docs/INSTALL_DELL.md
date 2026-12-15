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
2. Under **Sound output**, choose the USB adapter and set the volume low.
3. After hours, connect the adapter to the PA line and use **Test on PA**. Raise the volume to match the old bells.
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

## Build the image

`deploy/usb/build.sh` writes `dist/bluebird-bells.iso`. It needs Docker.
