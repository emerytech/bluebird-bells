"""HTTP API and static files.

Access: the bell computer itself (loopback) may use the front-desk buttons without
a PIN. Every other client, and every edit from anywhere, needs a PIN session.
"""
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import VERSION
from .audio import devices
from .engine import Busy
from .schedule import Invalid, validate
from .store import Conflict
from .templates import TEMPLATES

STATIC = os.path.join(os.path.dirname(__file__), "static")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
UPDATER = "/usr/local/sbin/bluebird-update"
UPDATES = "/var/lib/bluebird-update"      # written by deploy/bluebird-update, which runs as root
IDLE = 15 * 60
MAX_FAILS, LOCKOUT = 5, 60


class Deny(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Sessions:
    def __init__(self, store):
        self.store, self.live, self.fails, self.locked_until = store, {}, 0, 0.0
        self.lock = threading.Lock()

    def login(self, pin):
        with self.lock:
            if time.monotonic() < self.locked_until:
                raise Deny(429, "Too many wrong PINs. Wait a minute and try again.")
            if not self.store.get("pin"):
                raise Deny(403, "No PIN is set yet. Run the set-pin command on the bell computer.")
            if not self.store.check_pin(pin):
                self.fails += 1
                if self.fails >= MAX_FAILS:
                    self.fails, self.locked_until = 0, time.monotonic() + LOCKOUT
                raise Deny(403, "Wrong PIN")
            self.fails = 0
            token = secrets.token_urlsafe(32)
            self.live[token] = time.monotonic()
            return token

    def valid(self, token, touch=False):
        with self.lock:
            seen = self.live.get(token)
            if seen is None:
                return False
            if time.monotonic() - seen > IDLE:
                del self.live[token]
                return False
            if touch:
                self.live[token] = time.monotonic()
            return True

    def clear(self):
        with self.lock:
            self.live.clear()


def update_status():
    try:
        with open(os.path.join(UPDATES, "status.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"state": "none", "message": "", "at": 0}


_clock = {"at": -999.0, "ok": None}


def clock_synced():
    """True/False on Linux with systemd, None where it cannot be determined."""
    if time.monotonic() - _clock["at"] > (60 if _clock["ok"] else 5):
        _clock["at"] = time.monotonic()
        try:
            r = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                               capture_output=True, text=True, timeout=3)
            _clock["ok"] = {"yes": True, "no": False}.get(r.stdout.strip())
        except (OSError, subprocess.TimeoutExpired):
            _clock["ok"] = None
    return _clock["ok"]


def make_server(host, port, store, sounds, engine):
    sessions = Sessions(store)
    request_file = os.path.join(os.path.dirname(os.path.abspath(sounds.folder)), "update-request")

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "BlueBirdBells", ""
        timeout = 30

        def log_message(self, *args):
            pass

        # access
        def token(self):
            try:
                c = SimpleCookie(self.headers.get("Cookie", "")).get("bells")
                return c.value if c else ""
            except CookieError:
                return ""

        def authed(self, touch=False):
            return sessions.valid(self.token(), touch)

        def at_desk(self):
            # The Host check stops DNS rebinding from borrowing loopback trust.
            name = re.sub(r":\d+$", "", self.headers.get("Host", ""))
            return self.client_address[0] in ("127.0.0.1", "::1") and name in ("localhost", "127.0.0.1", "[::1]")

        def need_desk(self):
            if not self.authed(True) and not self.at_desk():
                raise Deny(401, "Enter the PIN first")

        def need_pin(self):
            if not self.authed(True):
                raise Deny(401, "Enter the PIN first")

        # plumbing
        def body(self, limit):
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                n = -1
            if not 0 <= n <= limit:
                self.close_connection = True
                raise Deny(413, "That file is too large")
            return self.rfile.read(n)

        def send(self, code, data, ctype="application/json", headers=()):
            if ctype == "application/json":
                data = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def handle_request(self):
            url = urlsplit(self.path)
            try:
                if self.command == "GET" and url.path in FILES:
                    name, ctype = FILES[url.path]
                    with open(os.path.join(STATIC, name), "rb") as f:
                        return self.send(200, f.read(), ctype)
                route = ROUTES.get((self.command, url.path))
                if not route:
                    raise Deny(404, "Not found")
                # Other websites cannot set this header, so they cannot drive the API.
                if self.command != "GET" and self.headers.get("X-Bells") != "1":
                    raise Deny(403, "Missing X-Bells header")
                self.query = {k: v[0] for k, v in parse_qs(url.query).items()}
                route(self)
            except Deny as e:
                self.close_connection = True
                self.send(e.code, {"error": str(e)})
            except (Busy, Conflict) as e:
                self.send(409, {"error": str(e)})
            except ValueError as e:      # includes Invalid and bad JSON
                self.send(400, {"error": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                print("bells web: %r" % e, file=sys.stderr, flush=True)
                self.send(500, {"error": "Something went wrong on the bell computer"})

        do_GET = do_POST = do_PUT = do_DELETE = handle_request

        def json_body(self):
            v = json.loads(self.body(1 << 20) or b"{}")
            if not isinstance(v, dict):
                raise ValueError("Expected an object")
            return v

        # routes
        def status(self):
            now = engine.clock().replace(microsecond=0)
            iso, day = now.date().isoformat(), engine.today()
            rings = {r["at"]: r["status"] for r in
                     store.rows("SELECT at,status FROM rings WHERE day=? AND kind='scheduled'", iso)}
            cfg, _ = store.config()
            problems = engine.problems()
            if clock_synced() is False:
                problems.append("The clock is not synced to the internet, so bells may be off")
            up = update_status()
            self.send(200, {
                "now": now.isoformat(), "school": cfg["school"], "muted": store.muted(iso),
                "day": {"id": day["id"], "name": day["name"], "reason": day["reason"],
                        "changed": store.override(iso) is not None,
                        "bells": [dict(b, status=rings.get(b["time"])) for b in day["bells"]]},
                "day_types": [{"id": k, "name": t["name"], "bells": t["bells"]}
                              for k, t in cfg["day_types"].items()],
                "configured": any(cfg["week"].values()) or bool(cfg["calendar"]),
                "needs_pin": not store.get("pin"), "playing": engine.current, "problems": problems,
                "version": VERSION, "ticking": engine.ticking(),
                "update_failed": up["message"] if up["state"] == "failed" and up.get("install") else None,
                "volume": engine.player.volume, "sound_check": engine.player.device == "default",
                "authed": self.authed(), "desk": self.authed() or self.at_desk()})

        def healthz(self):
            p = engine.problems()
            self.send(503 if p else 200, {"ok": not p, "problems": p})

        def ring(self):
            self.need_desk()
            engine.ring_now(store.config()[0]["ring_sound"])
            self.send(200, {"ok": True})

        def stop(self):
            self.need_desk()
            self.send(200, {"ok": engine.player.stop()})

        def note(self, label):
            now = engine.clock()
            store.log(now.date().isoformat(), now.strftime("%H:%M:%S"), "change", label)

        def today(self):
            self.need_desk()
            tid = self.json_body().get("day_type")    # null: follow calendar, "": no bells
            types = store.config()[0]["day_types"]
            if tid not in (None, "") and tid not in types:
                raise ValueError("That schedule does not exist")
            store.set_override(engine.clock().date().isoformat(), tid)
            self.note("Today back to normal schedule" if tid is None else
                      "Today set to " + (types[tid]["name"] if tid else "no bells"))
            self.send(200, {"ok": True})

        def mute(self):
            self.need_desk()
            on = self.json_body().get("muted")
            if not isinstance(on, bool):
                raise ValueError("muted must be true or false")
            store.set_muted(engine.clock().date().isoformat(), on)
            self.note("Bells muted for today" if on else "Bells unmuted")
            self.send(200, {"ok": True})

        def login(self):
            token = sessions.login(self.json_body().get("pin"))
            self.send(200, {"ok": True}, headers=[
                ("Set-Cookie", "bells=%s; HttpOnly; SameSite=Strict; Path=/" % token)])

        def first_pin(self):
            """Only before any PIN exists, and only at the bell computer itself."""
            if store.get("pin") or not self.at_desk():
                raise Deny(403, "A PIN is already set" if store.get("pin") else "Set the PIN at the bell computer")
            store.set_pin(str(self.json_body().get("pin", "")))
            self.note("PIN created")
            self.send(200, {"ok": True})

        def get_audio(self):
            self.need_pin()
            self.send(200, {"devices": devices(), "device": engine.player.device, "volume": engine.player.volume})

        def set_audio(self):
            self.need_pin()
            b = self.json_body()
            device, volume = b.get("device"), b.get("volume")
            if device is not None and device not in [d["id"] for d in devices()]:
                raise ValueError("That sound card is not connected")
            if volume is not None and (type(volume) is not int or not 0 <= volume <= 100):
                raise ValueError("Volume must be 0 to 100")
            if device is not None:
                store.set("audio_device", device)
            if volume is not None:
                store.set("volume", str(volume))
            engine.player.use(device, volume)
            self.note("Sound output changed")
            self.send(200, {"ok": True})

        def set_volume(self):
            """Front-desk volume. It cannot go silent: that is what Mute today is for."""
            self.need_desk()
            volume = self.json_body().get("volume")
            if type(volume) is not int or not 10 <= volume <= 100:
                raise ValueError("Volume must be 10 to 100")
            store.set("volume", str(volume))
            engine.player.use(volume=volume)
            self.note("Volume set to %d%%" % volume)
            self.send(200, {"ok": True})

        def get_update(self):
            self.need_pin()
            s = update_status()
            busy = os.path.exists(request_file) or (
                s["state"] in ("checking", "installing") and time.time() - s["at"] < 45 * 60)
            self.send(200, dict(s, busy=busy, current=VERSION, supported=os.path.exists(UPDATER)))

        def start_update(self):
            self.need_pin()
            action = self.json_body().get("action")
            if action not in ("check", "install"):
                raise ValueError("action must be check or install")
            if not os.path.exists(UPDATER):
                raise ValueError("Updates are not set up on this computer")
            if action == "install" and update_status()["state"] != "ready":
                raise ValueError("Check for updates first")
            with open(request_file + ".tmp", "w") as f:
                f.write(action)
            os.replace(request_file + ".tmp", request_file)
            if action == "install":
                self.note("Update to %s started" % update_status().get("version", ""))
            self.send(200, {"ok": True})

        def logout(self):
            with sessions.lock:
                sessions.live.pop(self.token(), None)
            self.send(200, {"ok": True})

        def pin(self):
            self.need_pin()
            store.set_pin(str(self.json_body().get("pin", "")))
            sessions.clear()
            self.note("PIN changed")
            self.send(200, {"ok": True})

        def get_config(self):
            self.need_pin()
            data, version = store.config()
            self.send(200, {"config": data, "version": version, "sounds": sounds.names(), "templates": TEMPLATES})

        def put_config(self):
            self.need_pin()
            b = self.json_body()
            version = store.save_config(validate(b.get("config"), sounds.names()), b.get("version"))
            self.note("Schedules edited")
            self.send(200, {"version": version})

        def get_sound(self):
            self.need_pin()
            with open(sounds.path(self.query.get("name", "")), "rb") as f:
                self.send(200, f.read(), "audio/wav")

        def add_sound(self):
            self.need_pin()
            self.send(200, {"name": sounds.add(self.query.get("name", ""), self.body(20 << 20))})

        def delete_sound(self):
            self.need_pin()
            name, (cfg, _) = self.query.get("name", ""), store.config()
            if name == cfg["ring_sound"] or any(b["sound"] == name for t in cfg["day_types"].values()
                                                for b in t["bells"]):
                raise ValueError("A bell still uses that sound")
            sounds.delete(name)
            self.send(200, {"ok": True})

        def test_sound(self):
            self.need_pin()
            device = self.query.get("device")
            if device and device not in [d["id"] for d in devices()]:
                raise ValueError("That sound card is not connected")
            engine.ring_now(self.query.get("name", ""), "Sound test", device)
            self.send(200, {"ok": True})

        def history(self):
            self.need_pin()
            self.send(200, {"rows": store.rows("SELECT * FROM rings ORDER BY day DESC, at DESC, id DESC LIMIT 200")})

    H = Handler
    ROUTES = {
        ("GET", "/api/status"): H.status, ("GET", "/healthz"): H.healthz,
        ("POST", "/api/ring"): H.ring, ("POST", "/api/stop"): H.stop,
        ("POST", "/api/today"): H.today, ("POST", "/api/mute"): H.mute,
        ("POST", "/api/volume"): H.set_volume, ("POST", "/api/login"): H.login, ("POST", "/api/logout"): H.logout, ("POST", "/api/pin"): H.pin,
        ("POST", "/api/first-pin"): H.first_pin,
        ("GET", "/api/audio"): H.get_audio, ("POST", "/api/audio"): H.set_audio,
        ("GET", "/api/config"): H.get_config, ("PUT", "/api/config"): H.put_config,
        ("GET", "/api/sound"): H.get_sound, ("POST", "/api/sound"): H.add_sound,
        ("DELETE", "/api/sound"): H.delete_sound, ("POST", "/api/sound/test"): H.test_sound,
        ("GET", "/api/update"): H.get_update, ("POST", "/api/update"): H.start_update,
        ("GET", "/api/log"): H.history,
    }
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server
