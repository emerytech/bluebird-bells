"""Sound files and playback. Every stored sound is a WAV so aplay can play it directly."""
import array
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import wave

MAX_SECONDS = 30
RATE = 48000

BUNDLED = os.path.join(os.path.dirname(__file__), "sounds")


class Sounds:
    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        if not self.names():
            self._generate("chime", [(659, 0.0), (523, 0.6), (587, 1.2), (392, 1.8)], 3.6, 1.6)
            self._generate("tone", [(880, 0.0)], 2.5, 0.0)
            self._generate("double-tone", [(784, 0.0), (988, 0.7)], 2.2, 1.2)
        self._add_bundled(BUNDLED)

    def _add_bundled(self, source):
        """Add the school's own sounds once each, so a deleted one stays deleted."""
        try:
            files = sorted(f for f in os.listdir(source) if f.lower().endswith((".wav", ".mp3")))
        except OSError:
            return
        seen_path = os.path.join(self.folder, ".bundled")
        try:
            with open(seen_path) as f:
                seen = f.read().splitlines()
        except OSError:
            seen = []
        for name in files:
            if name in seen:
                continue
            try:
                with open(os.path.join(source, name), "rb") as f:
                    self.add(os.path.splitext(name)[0], f.read())
            except (OSError, ValueError) as e:   # a bad sound file must not stop the bells
                print("bells: bundled sound %s: %s" % (name, e), file=sys.stderr, flush=True)
                continue
            with open(seen_path, "a") as f:
                f.write(name + "\n")

    def names(self):
        return sorted(f[:-4] for f in os.listdir(self.folder) if f.endswith(".wav") and not f.startswith("."))

    def path(self, name):
        if name not in self.names():
            raise ValueError("Sound does not exist")
        return os.path.join(self.folder, name + ".wav")

    def delete(self, name):
        os.remove(self.path(name))

    def add(self, title, data):
        name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")
        if not name:
            raise ValueError("Give the sound a name")
        if name in self.names():
            raise ValueError("A sound with that name already exists")
        with tempfile.TemporaryDirectory(dir=self.folder, prefix=".up") as tmp:
            src, out = os.path.join(tmp, "in"), os.path.join(tmp, "out.wav")
            with open(src, "wb") as f:
                f.write(data)
            if shutil.which("ffmpeg"):
                try:
                    ok = subprocess.run(
                        ["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file", "-i", src, "-vn",
                         "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", "-t", str(MAX_SECONDS + 1), out],
                        capture_output=True, timeout=60).returncode == 0
                except subprocess.TimeoutExpired:
                    ok = False
                if not ok:
                    raise ValueError("That file could not be read as audio")
            else:
                out = src
            try:
                with wave.open(out, "rb") as w:
                    seconds = w.getnframes() / float(w.getframerate())
            except (wave.Error, EOFError, ZeroDivisionError):
                raise ValueError("Only WAV files work until ffmpeg is installed")
            if not 0.1 <= seconds <= MAX_SECONDS:
                raise ValueError("Sounds must be between 0.1 and %d seconds" % MAX_SECONDS)
            os.replace(out, os.path.join(self.folder, name + ".wav"))
        return name

    def _generate(self, name, notes, length, decay):
        buf = array.array("h")
        for i in range(int(length * RATE)):
            t, v = i / RATE, 0.0
            for hz, start in notes:
                d = t - start
                if d >= 0:
                    env = min(1.0, d / 0.01) * (math.exp(-d * decay) if decay else 1.0)
                    v += env * (math.sin(2 * math.pi * hz * d) + 0.3 * math.sin(4 * math.pi * hz * d))
            fade = min(1.0, (length - t) / 0.1)
            buf.append(int(max(-1.0, min(1.0, v * 0.3 * fade)) * 32000))
        with wave.open(os.path.join(self.folder, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(buf.tobytes())


def cards(path="/proc/asound/cards"):
    """Sound cards on this Linux machine as [(id, name)]."""
    try:
        with open(path) as f:
            return re.findall(r"^\s*\d+ \[(\S+)\s*\]: (.+)$", f.read(), re.M)
    except OSError:
        return []


def devices():
    """ALSA outputs staff can choose from, as [{"id", "name"}]."""
    try:
        out = subprocess.run(["aplay", "-L"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    lines, found = out.splitlines(), []
    for i, line in enumerate(lines):
        if line.startswith("plughw:"):
            name = lines[i + 1].strip() if i + 1 < len(lines) and lines[i + 1].startswith(" ") else line
            found.append({"id": line.strip(), "name": name})
    # Monitor outputs last: a PA cable is never on one.
    return sorted(found, key=lambda d: bool(re.search("HDMI|DisplayPort", d["name"], re.I)))


def set_volume(device, percent):
    """Set the card's main level. Best effort: a bell still plays if the card has no mixer."""
    card = re.search(r"CARD=([^,]+)", device or "")
    base = ["amixer", "-q"] + (["-c", card.group(1)] if card else [])
    try:
        out = subprocess.run([a for a in base if a != "-q"] + ["scontrols"],
                             capture_output=True, text=True, timeout=5).stdout
        names = re.findall(r"'([^']+)',0", out)
        known = [n for n in ("Master", "PCM", "Speaker", "Headphone", "Line Out") if n in names]
        for i, name in enumerate(known):
            subprocess.run(base + ["sset", name, "%d%%" % (percent if i == 0 else 100), "unmute"],
                           capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


class Player:
    """Plays one file at a time. play() blocks and returns (status, detail)."""

    def __init__(self, command=None, device="default"):
        if command:
            self.command = shlex.split(command)
        elif shutil.which("aplay"):
            self.command = ["aplay", "-q", "-D", device]
        elif shutil.which("afplay"):
            self.command = ["afplay"]
        else:
            self.command = None
        self.device = device if not command and self.command and self.command[0] == "aplay" else None
        self.volume = None             # percent, or None to leave the mixer alone
        self.lock = threading.Lock()
        self.proc = None
        self.stopped = False

    def use(self, device=None, volume=None):
        if device and self.device:
            self.device, self.command = device, ["aplay", "-q", "-D", device]
        if volume is not None:
            self.volume = volume
            if self.proc and self.device:
                set_volume(self.device, volume)    # heard right away while a bell plays

    def problem(self):
        if not self.command or not shutil.which(self.command[0]):
            return "No audio player is installed (aplay)"
        return None

    def device_problem(self, found=None):
        """A missing or unplugged sound card, noticed before the next bell needs it."""
        if not self.device:
            return None
        ids = [c[0] for c in (cards() if found is None else found)]
        want = re.search(r"CARD=([^,]+)", self.device)
        if not ids:
            return "No sound card was found"
        if want and want.group(1) not in ids:
            return "The sound card for bells is unplugged (%s)" % want.group(1)
        return None

    def play(self, path, device=None):
        """device tries another card for this sound only."""
        if self.problem():
            return "failed", self.problem()
        command, device = self.command, device if self.device else None
        if device:
            command = ["aplay", "-q", "-D", device]
        if self.device and self.volume is not None:
            set_volume(device or self.device, self.volume)   # every time, so a replugged card is right too
        try:
            with self.lock:
                self.stopped = False
                self.proc = subprocess.Popen(command + [path], stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                err = self.proc.communicate(timeout=MAX_SECONDS + 10)[1]
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.communicate()
                return "failed", "Audio player hung"
            if self.stopped:
                return "stopped", ""
            if self.proc.returncode:
                return "failed", err.decode(errors="replace").strip() or "Audio player failed"
            return "rang", ""
        except OSError as e:
            return "failed", str(e)
        finally:
            with self.lock:
                self.proc = None

    def stop(self):
        with self.lock:
            if self.proc:
                self.stopped = True
                self.proc.terminate()
                return True
        return False
