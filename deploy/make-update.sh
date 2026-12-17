#!/bin/sh
# Build dist/bluebird-bells-update.tar.gz, which updates an installed bell computer.
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
COPYFILE_DISABLE=1 tar --no-xattrs -czf dist/bluebird-bells-update.tar.gz --exclude __pycache__ --exclude .DS_Store bells deploy
ls -lh dist/bluebird-bells-update.tar.gz
