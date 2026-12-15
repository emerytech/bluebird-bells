#!/bin/sh
# Install or update BlueBird Bells on Debian 13 or newer. Safe to run again.
#   sudo deploy/install.sh            scheduler + full-screen front-office display
#   sudo deploy/install.sh --no-kiosk scheduler only
set -eu
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
grep -q '^ID=debian' /etc/os-release || { echo "This installer supports Debian only"; exit 1; }
ver=$(sed -n 's/^VERSION_ID="*\([0-9]*\).*/\1/p' /etc/os-release)
[ "${ver:-99}" -ge 13 ] || { echo "Debian 13 or newer is needed (this is $ver)"; exit 1; }
cd "$(dirname "$0")/.."
kiosk=yes; [ "${1:-}" = "--no-kiosk" ] && kiosk=no

pkgs="python3 alsa-utils ffmpeg curl"
[ $kiosk = yes ] && pkgs="$pkgs cage xwayland chromium fonts-noto-core libpam-systemd dbus"
apt-get update -q
# shellcheck disable=SC2086
DEBIAN_FRONTEND=noninteractive apt-get install -yq $pkgs
# Keep an existing time service (chrony, ntp) if there is one.
systemctl is-active -q chrony ntpsec ntp 2>/dev/null || \
  DEBIAN_FRONTEND=noninteractive apt-get install -yq systemd-timesyncd

id bells >/dev/null 2>&1 || useradd --system --home-dir /var/lib/bluebird-bells --shell /usr/sbin/nologin --gid audio bells
install -d /opt/bluebird-bells
rm -rf /opt/bluebird-bells/bells
cp -R bells /opt/bluebird-bells/
chown -R root:root /opt/bluebird-bells
chmod -R u=rwX,go=rX /opt/bluebird-bells
[ -f /etc/bluebird-bells.env ] || cat > /etc/bluebird-bells.env <<'ENV'
BELLS_DATA=/var/lib/bluebird-bells
# Used until a sound card is chosen in Settings.
BELLS_AUDIO_DEVICE=default
# 127.0.0.1 = this computer only. 0.0.0.0 = other computers too (PIN required).
BELLS_HOST=127.0.0.1
BELLS_PORT=8420
ENV
install -m 755 deploy/bluebird-bells /usr/local/bin/bluebird-bells
install -m 644 deploy/bluebird-bells.service /etc/systemd/system/
install -d -o bells -g audio -m 750 /var/lib/bluebird-bells

if [ $kiosk = yes ]; then
  id bellkiosk >/dev/null 2>&1 || useradd --create-home --shell /usr/sbin/nologin bellkiosk
  cat > /etc/pam.d/bluebird-kiosk <<'PAM'
auth     required pam_unix.so nullok
account  required pam_unix.so
session  required pam_unix.so
session  required pam_systemd.so
PAM
  # The front-office browser can open the bell page and nothing else.
  install -d /etc/chromium/policies/managed
  install -m 644 deploy/kiosk-policy.json /etc/chromium/policies/managed/bluebird-bells.json
  install -m 644 deploy/bluebird-kiosk.service /etc/systemd/system/
fi
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
[ $kiosk = no ] || systemctl enable bluebird-kiosk
systemctl enable bluebird-bells
[ -d /run/systemd/system ] || { echo "Installed into an image; services start at boot."; exit 0; }
systemctl daemon-reload
if [ $kiosk = yes ]; then
  # D-Bus must learn about the polkit account installed above, or the display
  # cannot claim the monitor until the next reboot.
  systemctl reload dbus
  systemctl restart polkit
fi
systemctl restart bluebird-bells
[ $kiosk = no ] || systemctl restart bluebird-kiosk
cat <<'DONE'

Installed. Open Settings on the screen to create a PIN, then pick the sound card
and volume. Without a screen, use: sudo bluebird-bells set-pin, then audio.
DONE
