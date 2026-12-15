# The complete BlueBird Bells system. The USB stick runs it, and setup copies it to the PC.
FROM debian:13
ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i 's/^Components: main$/Components: main non-free-firmware/' /etc/apt/sources.list.d/debian.sources \
 && rm -f /usr/sbin/policy-rc.d /etc/dpkg/dpkg.cfg.d/docker-apt-speedup \
 && echo 'grub-efi-amd64 grub2/force_efi_extra_removable boolean true' | debconf-set-selections \
 && apt-get update && apt-get install -y --no-install-recommends \
    systemd systemd-sysv systemd-resolved systemd-timesyncd libnss-resolve libpam-systemd dbus udev kmod \
    linux-image-amd64 initramfs-tools live-boot live-boot-initramfs-tools \
    grub-efi-amd64 grub-efi-amd64-signed shim-signed efibootmgr \
    firmware-misc-nonfree firmware-intel-graphics firmware-realtek firmware-sof-signed intel-microcode \
    sudo whiptail passwd procps iproute2 iputils-ping nano less kbd console-setup \
    parted dosfstools e2fsprogs tzdata ca-certificates unattended-upgrades
COPY . /usr/src/bluebird-bells
RUN cd /usr/src/bluebird-bells && deploy/install.sh \
 && install -m 755 deploy/usb/bluebird-setup /usr/local/sbin/bluebird-setup \
 && install -m 644 deploy/usb/bluebird-setup.service /etc/systemd/system/ \
 && systemctl enable bluebird-setup systemd-networkd systemd-resolved systemd-timesyncd \
 && for u in bluebird-bells bluebird-kiosk; do \
      mkdir -p /etc/systemd/system/$u.service.d; \
      printf '[Unit]\nConditionKernelCommandLine=!bluebird.setup\n' > /etc/systemd/system/$u.service.d/not-on-usb.conf; done \
 && printf '[Match]\nName=en* eth*\n[Network]\nDHCP=yes\n' > /etc/systemd/network/20-wired.network \
 && printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades \
 && sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/; s/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="quiet fsck.repair=yes panic=10"/' /etc/default/grub \
 && echo 'LANG=C.UTF-8' > /etc/default/locale && passwd -l root \
 && apt-get clean && : > /etc/machine-id
