#!/bin/sh
# Build the files that update an installed bell computer:
#   dist/bluebird-bells-VERSION.bbu       signed, for Settings > Updates (USB or online)
#   dist/bluebird-bells-update.tar.gz     for PCs older than 0.2.0, installed by hand. Holds the school's own
#                                         sounds, so never publish it.
# Before building: raise VERSION in bells/__init__.py and rewrite deploy/NOTES.txt.
set -eu
cd "$(dirname "$0")/.."
key=${BELLS_SIGNING_KEY:-$HOME/.config/bluebird-bells/update-signing.pem}
ssl=openssl; [ ! -x /opt/homebrew/bin/openssl ] || ssl=/opt/homebrew/bin/openssl
[ -f "$key" ] || { echo "Signing key not found: $key"; exit 1; }
"$ssl" pkey -in "$key" -pubout | cmp -s - deploy/update-key.pem || { echo "That key does not match deploy/update-key.pem"; exit 1; }
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' bells/__init__.py)
export COPYFILE_DISABLE=1
opts="--exclude __pycache__ --exclude .DS_Store"
xa=; tar --no-xattrs -cf /dev/null deploy/NOTES.txt 2>/dev/null && xa=--no-xattrs
mkdir -p dist; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# shellcheck disable=SC2086
tar $xa -czf dist/bluebird-bells-update.tar.gz $opts bells deploy
# School sounds stay out: the PC already has its own.
# shellcheck disable=SC2086
tar $xa -czf "$tmp/payload.tar.gz" $opts --exclude '*.wav' --exclude '*.mp3' bells deploy
"$ssl" pkeyutl -sign -inkey "$key" -rawin -in "$tmp/payload.tar.gz" -out "$tmp/payload.sig"
tar $xa -cf "dist/bluebird-bells-$version.bbu" -C "$tmp" payload.tar.gz payload.sig
cp "dist/bluebird-bells-$version.bbu" dist/bluebird-bells.bbu   # the fixed name PCs download from the latest release
ls -lh "dist/bluebird-bells-$version.bbu" dist/bluebird-bells-update.tar.gz
