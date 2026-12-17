"""python3 -m bells serve | set-pin | set-audio DEVICE"""
import getpass
import os
import signal
import socket
import sys

from . import VERSION
from .audio import Player, Sounds
from .engine import Engine
from .store import Store
from .web import make_server


def notify(message):
    """Tell systemd we are alive. If ticks stop, systemd restarts the service."""
    addr = os.environ.get("NOTIFY_SOCKET")
    if addr:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.sendto(message, "\0" + addr[1:] if addr[0] == "@" else addr)


def main():
    env = os.environ.get
    data = env("BELLS_DATA", "data")
    os.makedirs(data, exist_ok=True)
    store = Store(os.path.join(data, "bells.db"))
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if command == "set-pin":
        piped = not sys.stdin.isatty()
        pin = sys.stdin.readline().strip() if piped else getpass.getpass("New PIN (6 to 12 digits): ")
        if not piped and getpass.getpass("Again: ") != pin:
            sys.exit("PINs did not match")
        try:
            store.set_pin(pin)
        except ValueError as e:
            sys.exit(str(e))
        return print("PIN saved")
    if command == "set-audio" and len(sys.argv) == 3:
        return store.set("audio_device", sys.argv[2])
    if command != "serve":
        sys.exit(__doc__)
    sounds = Sounds(os.path.join(data, "sounds"))
    player = Player(env("BELLS_PLAYER"), env("BELLS_AUDIO_DEVICE", "default"))
    volume = store.get("volume")
    player.use(store.get("audio_device"), int(volume) if volume else None)
    engine = Engine(store, sounds, player, on_tick=lambda: notify(b"WATCHDOG=1"))
    if store.get("app_version") != VERSION:
        now = engine.clock()
        store.log(now.date().isoformat(), now.strftime("%H:%M:%S"), "change", "Now running version " + VERSION)
        store.set("app_version", VERSION)
    server = make_server(env("BELLS_HOST", "127.0.0.1"), int(env("BELLS_PORT", "8420")), store, sounds, engine)
    engine.start()
    notify(b"READY=1")
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    print("BlueBird Bells on http://%s:%d" % server.server_address[:2], flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
