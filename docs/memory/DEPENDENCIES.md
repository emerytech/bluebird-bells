# Dependencies

No Python or JavaScript packages. Debian packages:
- `alsa-utils`: `aplay`, `alsamixer`
- `ffmpeg`: converts uploaded sounds to WAV (without it, WAV uploads only)
- `cage`, `xwayland`, `chromium`: full-screen display (Debian's cage will not start without xwayland)
- `openssl`: checks update signatures
- `systemd-timesyncd`: clock sync, unless another time service is running
