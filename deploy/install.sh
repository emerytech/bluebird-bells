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
kiosk=yes; only_packages=no
for a in "$@"; do case $a in
  --no-kiosk) kiosk=no ;;
  --packages-only) only_packages=yes ;;   # the updater does this part while bells keep running
  *) echo "Unknown option $a"; exit 1 ;;
esac; done
# Replace a file in one step, so a power cut cannot leave half of it.
put() { install -m "$1" "$2" "$3.new"; mv -f "$3.new" "$3"; }

pkgs="python3 alsa-utils ffmpeg curl openssl util-linux"
[ $kiosk = yes ] && pkgs="$pkgs cage xwayland chromium fonts-noto-core libpam-systemd dbus"
# Skip the network when everything is already here, so USB updates work offline.
missing=
for p in $pkgs; do
  dpkg-query -W -f '${Status}' "$p" 2>/dev/null | grep -q 'ok installed' || missing="$missing $p"
done
if [ -n "$missing" ]; then
  apt-get update -q
  # shellcheck disable=SC2086
  DEBIAN_FRONTEND=noninteractive apt-get install -yq $missing
fi
# Keep an existing time service (chrony, ntp) if there is one.
systemctl is-active -q chrony ntpsec ntp 2>/dev/null || \
  dpkg-query -W -f '${Status}' systemd-timesyncd 2>/dev/null | grep -q 'ok installed' || \
  DEBIAN_FRONTEND=noninteractive apt-get install -yq systemd-timesyncd

[ $only_packages = no ] || exit 0

id bells >/dev/null 2>&1 || useradd --system --home-dir /var/lib/bluebird-bells --shell /usr/sbin/nologin --gid audio bells
install -d /opt/bluebird-bells
rm -rf /opt/bluebird-bells/bells.new
cp -R bells /opt/bluebird-bells/bells.new
chown -R root:root /opt/bluebird-bells
chmod -R u=rwX,go=rX /opt/bluebird-bells
rm -rf /opt/bluebird-bells/bells
mv /opt/bluebird-bells/bells.new /opt/bluebird-bells/bells
[ -f /etc/bluebird-bells.env ] || cat > /etc/bluebird-bells.env <<'ENV'
BELLS_DATA=/var/lib/bluebird-bells
# Used until a sound card is chosen in Settings.
BELLS_AUDIO_DEVICE=default
# 127.0.0.1 = this computer only. 0.0.0.0 = other computers too (PIN required).
BELLS_HOST=127.0.0.1
BELLS_PORT=8420
ENV
grep -q '^BELLS_UPDATE_URL=' /etc/bluebird-bells.env || cat >> /etc/bluebird-bells.env <<'ENV'
# https address of the newest .bbu update file. Empty = updates from USB only.
BELLS_UPDATE_URL=https://github.com/emerytech/bluebird-bells/releases/latest/download/bluebird-bells.bbu
ENV
put 755 deploy/bluebird-bells /usr/local/bin/bluebird-bells
put 755 deploy/bluebird-update /usr/local/sbin/bluebird-update
install -d /usr/local/share/bluebird-bells
put 644 deploy/update-key.pem /usr/local/share/bluebird-bells/update-key.pem
for u in bluebird-bells.service bluebird-update.service bluebird-update.path bluebird-recover.service; do
  put 644 deploy/$u /etc/systemd/system/$u
done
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
  put 644 deploy/kiosk-policy.json /etc/chromium/policies/managed/bluebird-bells.json
  put 644 deploy/bluebird-kiosk.service /etc/systemd/system/bluebird-kiosk.service
fi
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
[ $kiosk = no ] || systemctl enable bluebird-kiosk
systemctl enable bluebird-bells bluebird-update.path bluebird-recover
[ -d /run/systemd/system ] || { echo "Installed into an image; services start at boot."; exit 0; }
systemctl daemon-reload
if [ $kiosk = yes ]; then
  # D-Bus must learn about the polkit account installed above, or the display
  # cannot claim the monitor until the next reboot.
  systemctl reload dbus
  systemctl restart polkit
fi
systemctl start bluebird-update.path
systemctl restart bluebird-bells
[ $kiosk = no ] || systemctl restart bluebird-kiosk
cat <<'DONE'

Installed. Open Settings on the screen to create a PIN, then pick the sound card
and volume. Without a screen, use: sudo bluebird-bells set-pin, then audio.
DONE
