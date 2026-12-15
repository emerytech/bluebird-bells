#!/bin/sh
# Runs inside the builder container. /w/root.tar in, /w/bluebird-bells.iso out.
set -eu
mkdir -p /r /iso/live /iso/boot/grub
tar xf /w/root.tar -C /r
cp /r/boot/vmlinuz-* /iso/live/vmlinuz
cp /r/boot/initrd.img-* /iso/live/initrd.img
touch /iso/bluebird-usb
mksquashfs /r /iso/live/filesystem.squashfs -comp zstd -noappend -no-progress -e .dockerenv
cp /src/deploy/usb/grub.cfg /iso/boot/grub/grub.cfg
# Signed boot files, so Secure Boot can stay on.
truncate -s 12M /efi.img
mkfs.vfat -n BELLS-USB /efi.img
mmd -i /efi.img ::/EFI ::/EFI/BOOT ::/EFI/debian ::/boot ::/boot/grub
mcopy -i /efi.img /r/usr/lib/shim/shimx64.efi.signed ::/EFI/BOOT/BOOTX64.EFI
mcopy -i /efi.img /r/usr/lib/shim/mmx64.efi.signed ::/EFI/BOOT/mmx64.efi
mcopy -i /efi.img /r/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed ::/EFI/BOOT/grubx64.efi
printf 'search --no-floppy --set=root --file /bluebird-usb\nset prefix=($root)/boot/grub\nconfigfile ($root)/boot/grub/grub.cfg\n' > /redirect.cfg
mcopy -i /efi.img /redirect.cfg ::/EFI/debian/grub.cfg
mcopy -i /efi.img /redirect.cfg ::/boot/grub/grub.cfg
xorriso -as mkisofs -quiet -V BLUEBIRD_BELLS -J -R -o /w/bluebird-bells.iso \
  -append_partition 2 0xef /efi.img -appended_part_as_gpt \
  -e --interval:appended_partition_2:all:: -no-emul-boot /iso
