#!/bin/sh
# Build dist/bluebird-bells.iso, the USB installer. Needs Docker. Run from anywhere.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p dist
docker build --platform linux/amd64 -f deploy/usb/Dockerfile --output type=tar,dest=dist/root.tar .
docker build -t bluebird-iso - <<'D'
FROM debian:13
RUN apt-get update && apt-get install -y --no-install-recommends xorriso squashfs-tools mtools dosfstools
D
docker run --rm -v "$PWD/dist":/w -v "$PWD":/src:ro bluebird-iso sh /src/deploy/usb/mkiso.sh
(cd dist && shasum -a 256 bluebird-bells.iso > bluebird-bells.iso.sha256)
ls -lh dist/bluebird-bells.iso
