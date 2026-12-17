"""Decides when bells ring. See CLAUDE.md section 3 before changing this file."""
import queue
import sys
import threading
import time
from datetime import datetime, timedelta

from .schedule import resolve

GRACE = timedelta(seconds=30)   # later than this, a bell is recorded as missed, never rung
LOOKBACK = timedelta(days=1)


class Busy(Exception):
    pass


class Engine:
    def __init__(self, store, sounds, player, clock=datetime.now, on_tick=None):
        self.store, self.sounds, self.player = store, sounds, player
        self.clock, self.on_tick = clock, on_tick
        self.jobs = queue.Queue()
        self.current = None            # {"kind", "label"} while a sound is queued or playing
        self.last_tick_mono = None
        self.error = None
        self._saved = None
        self.lock = threading.RLock()
        store.run("UPDATE rings SET status='failed', detail='Service stopped during this bell' "
                  "WHERE status='ringing'")

    def today(self, day=None):
        day = day or self.clock().date()
        cfg, _ = self.store.config()
        return resolve(cfg, self.store.override(day.isoformat()), day)

    def tick(self):
        now = self.clock()
        with self.lock:
            saved = self.store.get("last_tick")
            last = self._saved or (datetime.fromisoformat(saved) if saved else now)
            if now < last:             # clock moved back; claims still prevent repeats
                last = now - GRACE
            last = max(last, now - LOOKBACK)
            day = last.date()
            while day <= now.date():
                self._day(day, last, now)
                day += timedelta(days=1)
            if not saved or self._saved is None or now < self._saved \
                    or now - datetime.fromisoformat(saved) >= timedelta(seconds=5):
                self.store.set("last_tick", now.isoformat())
            self._saved = now

    def _day(self, day, last, now):
        iso = day.isoformat()
        for b in self.today(day)["bells"]:
            due = datetime.fromisoformat(iso + "T" + b["time"])
            if not last < due <= now:
                continue
            late = now - due > GRACE
            status = "missed" if late else "muted" if self.store.muted(iso) else "ringing"
            row = self.store.claim(iso, b["time"], b["label"], b["sound"], status)
            if row and status == "ringing":
                if self.current and self.current["kind"] == "manual":
                    self.player.stop()  # a scheduled bell outranks a manual one
                self._enqueue(row, "scheduled", b["label"], b["sound"])

    def _enqueue(self, row, kind, label, sound, device=None):
        self.current = self.current or {"kind": kind, "label": label}
        self.jobs.put((row, kind, label, sound, device))

    def ring_now(self, sound, label="Ring now", device=None):
        self.sounds.path(sound)
        with self.lock:
            if self.current:
                raise Busy("A bell is already ringing")
            now = self.clock()
            row = self.store.log(now.date().isoformat(), now.strftime("%H:%M:%S"), "manual", label, sound, "ringing")
            self._enqueue(row, "manual", label, sound, device)

    def work_one(self, timeout=None):
        row, kind, label, sound, device = self.jobs.get(timeout=timeout)
        with self.lock:
            self.current = {"kind": kind, "label": label}
        status, detail = "failed", ""
        try:
            for attempt in range(2):
                status, detail = self.player.play(self.sounds.path(sound), device)
                if status != "failed":
                    break
                if attempt == 0:
                    time.sleep(0.5)
        except Exception as e:
            detail = str(e)
        finally:
            self.store.finish(row, status, detail)
            with self.lock:
                if self.jobs.empty():
                    self.current = None

    def start(self):
        def forever(step):
            while True:
                try:
                    step()
                except Exception as e:     # keep going: the next bell still matters
                    self.error = str(e)
                    print("bells: %r" % e, file=sys.stderr, flush=True)
                    time.sleep(1)

        def step():
            self.tick()
            self.error = None
            self.last_tick_mono = time.monotonic()
            if self.on_tick:
                self.on_tick()
            time.sleep(0.2)
        self.tick()                        # fail loudly at startup if the data is unusable
        self.last_tick_mono = time.monotonic()
        threading.Thread(target=forever, args=(step,), daemon=True).start()
        threading.Thread(target=forever, args=(self.work_one,), daemon=True).start()

    def ticking(self):
        return self.last_tick_mono is not None and time.monotonic() - self.last_tick_mono <= 5

    def problems(self):
        out = []
        if not self.ticking():
            out.append("The bell scheduler has stopped" + (": " + self.error if self.error else ""))
        audio = self.player.problem() or self.player.device_problem()
        if audio:
            out.append(audio)
        if self.player.volume == 0:
            out.append("The volume is at 0, so bells cannot be heard")
        last = self.store.rows("SELECT * FROM rings WHERE kind IN ('scheduled','manual') "
                               "AND status NOT IN ('ringing','muted') ORDER BY day DESC, at DESC, id DESC LIMIT 1")
        if last and last[0]["status"] in ("failed", "missed"):
            r = last[0]
            at = datetime.strptime(r["at"], "%H:%M:%S").strftime("%I:%M %p").lstrip("0")
            out.append("%s at %s %s" % (r["label"], at,
                       "was missed while the system was off" if r["status"] == "missed"
                       else "did not play. Check the sound card and its cable. Details are in Settings, History."))
        return out
