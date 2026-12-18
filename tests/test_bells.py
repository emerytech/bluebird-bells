import http.client
import json
import os
import tempfile
import threading
import types
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from bells import audio, web
from bells.audio import Player, Sounds, cards
from bells.engine import Busy, Engine
from bells.schedule import DAYS, Invalid, default_config, resolve, validate
from bells.store import Conflict, Store
from bells.web import make_server

audio.BUNDLED = os.devnull       # a sound someone added on this computer must not affect tests
updater = types.ModuleType("updater")
with open(os.path.join(os.path.dirname(__file__), "..", "deploy", "bluebird-update")) as f:
    exec(compile(f.read(), "bluebird-update", "exec"), updater.__dict__)
SOUNDS = ["chime", "tone", "double-tone"]
MON = datetime(2026, 12, 14, 7, 59, 59)


class FakePlayer:
    device, volume = None, None

    def use(self, device=None, volume=None):
        self.device, self.volume = device or self.device, volume if volume is not None else self.volume

    def __init__(self):
        self.played, self.result, self.stops = [], ("rang", ""), 0

    def problem(self):
        return None

    device_problem = problem

    def play(self, path, device=None):
        self.played.append(os.path.basename(path))
        return self.result

    def stop(self):
        self.stops += 1
        return True


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = MON
        self.sounds = Sounds.__new__(Sounds)
        self.sounds.folder = os.path.join(self.tmp.name, "s")
        os.makedirs(self.sounds.folder)
        for s in SOUNDS:
            open(os.path.join(self.sounds.folder, s + ".wav"), "wb").close()
        self.player = FakePlayer()
        self.boot()
        cfg, v = self.store.config()
        cfg["week"].update(dict.fromkeys(DAYS[:5], "regular"))
        self.store.save_config(validate(cfg, SOUNDS), v)

    def boot(self):
        self.store = Store(os.path.join(self.tmp.name, "b.db"))
        self.engine = Engine(self.store, self.sounds, self.player, clock=lambda: self.now)

    def at(self, text, day=14):
        self.now = datetime.fromisoformat("2026-12-%02dT%s" % (day, text))
        self.engine.tick()
        while not self.engine.jobs.empty():
            self.engine.work_one()

    def statuses(self):
        return [(r["at"], r["status"]) for r in self.store.rows("SELECT * FROM rings WHERE kind='scheduled' ORDER BY id")]


class EngineTests(Base):
    def test_rings_exactly_once(self):
        for t in ("07:59:59", "08:00:00", "08:00:00.200000", "08:00:05"):
            self.at(t)
        self.assertEqual(self.statuses(), [("08:00:00", "rang")])
        self.assertEqual(len(self.player.played), 1)

    def test_full_day(self):
        self.at("07:59:59")
        t = MON
        while t.hour < 16:
            t += timedelta(seconds=7)
            self.at(t.strftime("%H:%M:%S"))
        self.assertEqual([a for a, s in self.statuses() if s == "rang"], ["08:00:00", "11:30:00", "12:00:00", "15:15:00"])

    def test_restart_does_not_repeat(self):
        self.at("07:59:59")
        self.at("08:00:00")
        self.boot()
        self.at("08:00:02")
        self.assertEqual(len(self.player.played), 1)

    def test_short_outage_rings_late_long_outage_is_missed(self):
        self.at("07:59:59")
        self.boot()
        self.at("08:00:20")
        self.assertEqual(self.statuses(), [("08:00:00", "rang")])
        self.boot()
        self.at("11:45:00")
        self.assertEqual(self.statuses()[-1], ("11:30:00", "missed"))
        self.assertEqual(len(self.player.played), 1)
        self.assertTrue(self.engine.problems())

    def test_first_start_does_not_report_old_bells(self):
        self.at("13:00:00")
        self.assertEqual(self.statuses(), [])

    def test_clock_jump_ahead_then_back_still_rings(self):
        self.at("07:50:00")
        self.at("09:00:00")
        self.at("07:50:10")
        self.at("07:59:59")
        self.at("08:00:00")
        self.assertEqual(self.statuses(), [("08:00:00", "rang")])

    def test_clock_back_does_not_repeat(self):
        self.at("07:59:59")
        self.at("08:00:01")
        self.at("07:59:58")
        self.at("08:00:00")
        self.assertEqual(len(self.player.played), 1)

    def test_mute_only_today(self):
        self.at("07:59:59")
        self.store.set_muted("2026-12-14", True)
        self.at("08:00:00")
        self.assertEqual(self.statuses(), [("08:00:00", "muted")])
        self.at("07:59:59", 15)
        self.at("08:00:00", 15)
        self.assertEqual(len(self.player.played), 1)

    def test_override(self):
        self.at("09:00:00")
        self.store.set_override("2026-12-14", "early-out")
        self.at("11:30:00")
        self.at("12:29:59")
        self.at("12:30:00")
        self.assertEqual(self.statuses(), [("12:30:00", "rang")])

    def test_failure_is_retried_recorded_and_visible(self):
        self.player.result = ("failed", "device busy")
        self.at("07:59:59")
        self.at("08:00:00")
        self.assertEqual(len(self.player.played), 2)
        self.assertEqual(self.statuses(), [("08:00:00", "failed")])
        self.assertIn("8:00 AM did not play", self.engine.problems()[-1])
        self.assertEqual(self.store.rows("SELECT detail FROM rings")[0]["detail"], "device busy")

    def test_scheduled_outranks_manual(self):
        self.at("07:59:59")
        self.engine.ring_now("chime")
        with self.assertRaises(Busy):
            self.engine.ring_now("chime")
        self.at("08:00:00")
        self.assertEqual(self.player.stops, 1)
        self.assertEqual(self.statuses(), [("08:00:00", "rang")])


class ScheduleTests(unittest.TestCase):
    def test_fresh_install_is_silent(self):
        cfg = validate(default_config(), SOUNDS)
        for i in range(7):
            self.assertEqual(resolve(cfg, None, date(2026, 12, 14 + i))["bells"], [])

    def test_precedence(self):
        cfg = default_config()
        cfg["week"]["mon"] = "regular"
        cfg["calendar"] = [{"start": "2026-12-14", "end": "2026-12-18", "day_type": None, "note": "Break"}]
        cfg = validate(cfg, SOUNDS)
        self.assertEqual(resolve(cfg, None, date(2026, 12, 14))["reason"], "Break")
        self.assertEqual(resolve(cfg, "early-out", date(2026, 12, 14))["id"], "early-out")
        self.assertEqual(resolve(cfg, None, date(2026, 12, 21))["id"], "regular")

    def test_rejects(self):
        def bad(change):
            cfg = default_config()
            change(cfg)
            with self.assertRaises(Invalid):
                validate(cfg, SOUNDS)
        bell = lambda c: c["day_types"]["regular"]["bells"]
        bad(lambda c: bell(c)[0].update(time="25:00"))
        bad(lambda c: bell(c)[0].update(time="11:30"))
        bad(lambda c: bell(c)[0].update(sound="../x"))
        bad(lambda c: c["week"].update(mon="gone"))
        bad(lambda c: c.pop("week"))
        bad(lambda c: c["calendar"].extend([{"start": "2026-12-14", "end": "2026-12-18", "day_type": None, "note": "a"},
                                            {"start": "2026-12-18", "end": "2026-12-19", "day_type": None, "note": "b"}]))
        with self.assertRaises(Invalid):
            validate(None, SOUNDS)


class TemplateTests(unittest.TestCase):
    def test_templates_are_valid_and_complete(self):
        from bells.templates import TEMPLATES
        for t in TEMPLATES:
            used = {b["sound"] for d in t["day_types"].values() for b in d["bells"]}
            cfg = dict(default_config(), day_types=t["day_types"], week=t["week"])
            cfg = validate(cfg, SOUNDS + sorted(used))
            self.assertEqual(set(t["week"]), set(DAYS))
        nen = TEMPLATES[0]["day_types"]
        self.assertEqual([len(nen[k]["bells"]) for k in ("nen-normal", "nen-career", "nen-holidays", "nen-dismissal")],
                         [21, 30, 22, 1])
        monday = resolve(cfg, None, date(2026, 12, 21))
        self.assertEqual((monday["name"], monday["bells"][0]["time"], monday["bells"][-1]["time"]),
                         ("Normal Day Bells", "07:50:00", "15:06:00"))
        self.assertEqual(resolve(cfg, None, date(2026, 12, 19))["bells"], [])


class AudioTests(unittest.TestCase):
    def test_generate_upload_and_play(self):
        with tempfile.TemporaryDirectory() as d:
            s = Sounds(d)
            self.assertEqual(s.names(), sorted(SOUNDS))
            with open(s.path("tone"), "rb") as f:
                self.assertEqual(s.add("../../My Bell!", f.read()), "my-bell")
            with self.assertRaises(ValueError):
                s.add("junk", b"not audio")
            with self.assertRaises(ValueError):
                s.path("../b")
            self.assertEqual(Player("true").play(s.path("tone"))[0], "rang")
            self.assertEqual(Player("false").play(s.path("tone"))[0], "failed")
            self.assertEqual(Player("no-such-player").play(s.path("tone"))[0], "failed")

    def test_trying_a_card_does_not_switch_to_it(self):
        p = Player("true")
        p.device, seen = "plughw:CARD=A", []
        with mock.patch("bells.audio.subprocess.Popen", side_effect=lambda c, **k: seen.append(c) or (_ for _ in ()).throw(OSError("x"))):
            p.play("a.wav", "plughw:CARD=B")
            p.play("a.wav")
        self.assertEqual(seen, [["aplay", "-q", "-D", "plughw:CARD=B", "a.wav"], ["true", "a.wav"]])
        self.assertEqual(p.device, "plughw:CARD=A")

    def test_bundled_sounds_added_once(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as src:
            Sounds(d)._generate("x", [(440, 0.0)], 0.5, 0.0)
            os.rename(os.path.join(d, "x.wav"), os.path.join(src, "Old Bell.wav"))
            with open(os.path.join(src, "broken.wav"), "wb") as f:
                f.write(b"junk")
            with mock.patch("bells.audio.BUNDLED", src), mock.patch("sys.stderr"):
                s = Sounds(d)
                self.assertIn("old-bell", s.names())
                self.assertNotIn("broken", s.names())
                s.delete("old-bell")
                self.assertNotIn("old-bell", Sounds(d).names())

    def test_card_detection(self):
        with tempfile.NamedTemporaryFile("w", suffix="cards") as f:
            f.write(" 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n                      HDA Intel PCH at 0x1\n"
                    " 1 [CODEC          ]: USB-Audio - USB Audio CODEC\n                      Burr-Brown\n")
            f.flush()
            found = cards(f.name)
        self.assertEqual([c[0] for c in found], ["PCH", "CODEC"])
        p = Player("true")
        self.assertIsNone(p.device_problem([]))
        p.device = "plughw:CARD=CODEC,DEV=0"
        self.assertIsNone(p.device_problem(found))
        self.assertIn("unplugged", p.device_problem(found[:1]))
        self.assertIn("No sound card", p.device_problem([]))

    def test_stop(self):
        p, out = Player("sleep"), []
        t = threading.Thread(target=lambda: out.append(p.play("5")))
        t.start()
        while not p.stop():
            pass
        t.join(3)
        self.assertEqual(out[0][0], "stopped")


class UpdaterTests(unittest.TestCase):
    def test_waits_for_a_gap_between_bells(self):
        def at(now, bells, playing=None):
            return updater.quiet({"now": "2026-12-14T" + now, "playing": playing,
                                  "day": {"bells": [{"time": t} for t in bells]}})
        self.assertTrue(at("08:05:00", ["08:00:00", "09:00:00"]))
        self.assertFalse(at("08:58:30", ["08:00:00", "09:00:00"]))
        self.assertFalse(at("09:00:10", ["08:00:00", "09:00:00"]))
        self.assertFalse(at("08:05:00", [], {"label": "x"}))
        self.assertFalse(at("23:58:00", []))

    def test_versions_compare_as_numbers(self):
        self.assertGreater(updater.number('VERSION = "0.10.0"'), updater.number('VERSION = "0.9.9"'))
        with self.assertRaises(updater.Problem):
            updater.number("VERSION = 'x'")

    def test_damaged_file_is_refused(self):
        with self.assertRaises(updater.Problem):
            updater.unpack(b"not an update")


class WebTests(Base):
    def setUp(self):
        super().setUp()
        self.store.set_pin("135790")
        self.engine.tick()
        self.server = make_server("127.0.0.1", 0, self.store, self.sounds, self.engine)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cookie = ""

    def call(self, method, path, body=None, host="localhost", header=True):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        hd = {"Host": host, "Cookie": self.cookie}
        if header:
            hd["X-Bells"] = "1"
        c.request(method, path, json.dumps(body) if body is not None else None, hd)
        r = c.getresponse()
        data = r.read()
        if r.getheader("Set-Cookie"):
            self.cookie = r.getheader("Set-Cookie").split(";")[0]
        c.close()
        return r.status, json.loads(data) if data[:1] == b"{" else data

    DESK = [("POST", "/api/ring", {}), ("POST", "/api/stop", {}),
            ("POST", "/api/today", {"day_type": "early-out"}), ("POST", "/api/mute", {"muted": True}),
            ("POST", "/api/volume", {"volume": 45})]
    PIN = [("GET", "/api/config", None), ("PUT", "/api/config", {}), ("POST", "/api/pin", {"pin": "111111"}),
           ("GET", "/api/sound?name=chime", None), ("POST", "/api/sound?name=x", {}),
           ("DELETE", "/api/sound?name=tone", None), ("POST", "/api/sound/test?name=tone", {}), ("GET", "/api/log", None),
           ("GET", "/api/audio", None), ("POST", "/api/audio", {"volume": 40}),
           ("GET", "/api/update", None), ("POST", "/api/update", {"action": "check"})]

    def test_desk_actions(self):
        for m, p, b in self.DESK:
            self.assertEqual(self.call(m, p, b, host="bells.lan")[0], 401, p)      # not the desk
            self.assertEqual(self.call(m, p, b, header=False)[0], 403, p)          # cross-site
            self.assertEqual(self.call(m, p, b)[0], 200, p)                        # the desk

    def test_pin_routes(self):
        for m, p, b in self.PIN:
            self.assertEqual(self.call(m, p, b)[0], 401, p)
        self.assertEqual(self.call("POST", "/api/login", {"pin": "000000"})[0], 403)
        self.assertEqual(self.call("POST", "/api/login", {"pin": "135790"})[0], 200)
        for m, p, b in self.PIN:
            if p != "/api/pin":
                self.assertNotIn(self.call(m, p, b)[0], (401, 403), p)
        self.assertEqual(self.call("POST", "/api/pin", {"pin": "246802"})[0], 200)
        self.assertEqual(self.call("GET", "/api/log")[0], 401)                     # old session ended

    def test_first_pin_only_once_and_only_at_desk(self):
        self.assertEqual(self.call("POST", "/api/first-pin", {"pin": "999999"})[0], 403)    # already set
        self.store.run("DELETE FROM kv WHERE k='pin'")
        self.assertTrue(self.call("GET", "/api/status")[1]["needs_pin"])
        self.assertEqual(self.call("POST", "/api/first-pin", {"pin": "999999"}, host="bells.lan")[0], 403)
        self.assertEqual(self.call("POST", "/api/first-pin", {"pin": "12"})[0], 400)
        self.assertEqual(self.call("POST", "/api/first-pin", {"pin": "999999"})[0], 200)
        self.assertEqual(self.call("POST", "/api/first-pin", {"pin": "888888"})[0], 403)
        self.assertEqual(self.call("POST", "/api/login", {"pin": "999999"})[0], 200)

    def test_audio_validation(self):
        self.call("POST", "/api/login", {"pin": "135790"})
        self.assertEqual(self.call("POST", "/api/audio", {"volume": 101})[0], 400)
        self.assertEqual(self.call("POST", "/api/audio", {"device": "file:/etc/x"})[0], 400)
        self.assertEqual(self.call("POST", "/api/audio", {"volume": 35})[0], 200)
        self.assertEqual((self.player.volume, self.store.get("volume")), (35, "35"))

    def test_desk_volume_cannot_silence_bells(self):
        for bad in (0, 9, 101, "50", None, True):
            self.assertEqual(self.call("POST", "/api/volume", {"volume": bad})[0], 400, bad)
        self.assertEqual(self.call("POST", "/api/volume", {"volume": 10})[0], 200)
        self.assertEqual((self.player.volume, self.store.get("volume")), (10, "10"))
        self.assertEqual(self.call("GET", "/api/status")[1]["volume"], 10)
        self.player.volume = 0
        self.assertTrue(any("volume" in p for p in self.engine.problems()))

    def test_sound_check_needed_until_a_card_is_chosen(self):
        self.player.device = "default"
        self.assertTrue(self.call("GET", "/api/status")[1]["sound_check"])
        self.player.device = "plughw:CARD=PCH,DEV=0"
        self.assertFalse(self.call("GET", "/api/status")[1]["sound_check"])
        self.call("POST", "/api/login", {"pin": "135790"})
        self.assertEqual(self.call("POST", "/api/sound/test?name=tone&device=file:/etc/x")[0], 400)

    def test_update_requests(self):
        self.call("POST", "/api/login", {"pin": "135790"})
        want = os.path.join(self.tmp.name, "update-request")
        ask = lambda a: self.call("POST", "/api/update", {"action": a})[0]
        self.assertEqual(ask("check"), 400)                        # no updater on this computer
        with mock.patch.object(web, "UPDATER", __file__), mock.patch.object(web, "UPDATES", self.tmp.name):
            self.assertEqual(ask("rm -rf /"), 400)
            self.assertEqual(ask("install"), 400)                  # nothing was found yet
            self.assertFalse(os.path.exists(want))
            self.assertEqual(ask("check"), 200)
            with open(want) as f:
                self.assertEqual(f.read(), "check")
            self.assertTrue(self.call("GET", "/api/update")[1]["busy"])
            with open(os.path.join(self.tmp.name, "status.json"), "w") as f:
                json.dump({"state": "failed", "message": "old version back", "at": 1, "install": True}, f)
            self.assertEqual(self.call("GET", "/api/status")[1]["update_failed"], "old version back")

    def test_lockout(self):
        for _ in range(5):
            self.call("POST", "/api/login", {"pin": "1"})
        self.assertEqual(self.call("POST", "/api/login", {"pin": "135790"})[0], 429)

    def test_config_conflict_and_in_use_sound(self):
        self.call("POST", "/api/login", {"pin": "135790"})
        doc = self.call("GET", "/api/config")[1]
        doc["config"]["school"] = "New"
        self.assertEqual(self.call("PUT", "/api/config", doc)[0], 200)
        self.assertEqual(self.call("PUT", "/api/config", doc)[0], 409)
        self.assertEqual(self.call("DELETE", "/api/sound?name=chime")[0], 400)

    def test_public(self):
        self.assertEqual(self.call("GET", "/")[0], 200)
        self.assertEqual(self.call("GET", "/../store.py")[0], 404)
        s = self.call("GET", "/api/status", host="bells.lan")[1]
        self.assertEqual((s["desk"], s["authed"], s["day"]["id"]), (False, False, "regular"))


if __name__ == "__main__":
    unittest.main()
