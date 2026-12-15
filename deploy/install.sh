#!/bin/sh
# Install or update BlueBird Bells on Debian 12 or newer. Safe to run again.
#   sudo deploy/install.sh            scheduler + full-screen front-office display
#   sudo deploy/install.sh --no-kiosk scheduler only
set -eu
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
grep -q '^ID=debian' /etc/os-release || { echo "This installer supports Debian only"; exit 1; }
cd "$(dirname "$0")/.."
kiosk=yes; [ "${1:-}" = "--no-kiosk" ] && kiosk=no

pkgs="python3 alsa-utils ffmpeg curl"
[ $kiosk = yes ] && pkgs="$pkgs cage chromium fonts-noto-core libpam-systemd dbus"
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
# Run "aplay -L" and pick the plughw: line for the USB audio interface.
BELLS_AUDIO_DEVICE=default
# 127.0.0.1 = this computer only. 0.0.0.0 = other computers too (PIN required).
BELLS_HOST=127.0.0.1
BELLS_PORT=8420
ENV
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
  install -m 644 deploy/bluebird-kiosk.service /etc/systemd/system/
fi
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
systemctl daemon-reload
systemctl enable bluebird-bells
systemctl restart bluebird-bells
if [ $kiosk = yes ]; then systemctl enable bluebird-kiosk; systemctl restart bluebird-kiosk; fi
cat <<'DONE'

Installed. Set the settings PIN next:
  cd /opt/bluebird-bells && sudo -u bells env BELLS_DATA=/var/lib/bluebird-bells python3 -m bells set-pin
DONE
