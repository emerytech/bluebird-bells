"""SQLite persistence. One connection behind one lock."""
import hashlib
import hmac
import json
import os
import sqlite3
import threading

from .schedule import default_config

# Append-only. Never edit or renumber a shipped migration.
MIGRATIONS = [
    """CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
       CREATE TABLE overrides (day TEXT PRIMARY KEY, day_type TEXT NOT NULL);
       CREATE TABLE mutes (day TEXT PRIMARY KEY);
       CREATE TABLE rings (
         id INTEGER PRIMARY KEY, day TEXT NOT NULL, at TEXT NOT NULL,
         kind TEXT NOT NULL, label TEXT NOT NULL, sound TEXT NOT NULL,
         status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '');
       CREATE UNIQUE INDEX one_ring_per_slot ON rings(day, at) WHERE kind = 'scheduled';""",
]


class Conflict(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        for n, sql in enumerate(MIGRATIONS[version:], version + 1):
            self.db.executescript("BEGIN; %s; PRAGMA user_version=%d; COMMIT;" % (sql, n))
        if self.get("config") is None:
            self.set("config", json.dumps({"version": 1, "data": default_config()}))

    def run(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args)

    def rows(self, sql, *args):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def get(self, key):
        r = self.rows("SELECT v FROM kv WHERE k=?", key)
        return r[0]["v"] if r else None

    def set(self, key, value):
        self.run("INSERT INTO kv VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", key, value)

    # config
    def config(self):
        doc = json.loads(self.get("config"))
        return doc["data"], doc["version"]

    def save_config(self, data, version):
        with self.lock:
            if self.config()[1] != version:
                raise Conflict("Someone else changed the schedule. Reload and try again.")
            self.set("config", json.dumps({"version": version + 1, "data": data}))
            return version + 1

    # today
    def override(self, day):
        r = self.rows("SELECT day_type FROM overrides WHERE day=?", day)
        return r[0]["day_type"] if r else None

    def set_override(self, day, day_type):
        if day_type is None:
            self.run("DELETE FROM overrides WHERE day=?", day)
        else:
            self.run("INSERT INTO overrides VALUES(?,?) ON CONFLICT(day) DO UPDATE SET day_type=excluded.day_type",
                     day, day_type)

    def muted(self, day):
        return bool(self.rows("SELECT 1 FROM mutes WHERE day=?", day))

    def set_muted(self, day, on):
        self.run("INSERT OR IGNORE INTO mutes VALUES(?)" if on else "DELETE FROM mutes WHERE day=?", day)

    # rings
    def claim(self, day, at, label, sound, status):
        """Atomically take a scheduled slot. Returns a row id, or None if already handled.

        A 'missed' row may be replaced: a clock that jumped ahead and was then
        corrected must not cost the real bell.
        """
        with self.lock:
            if status != "missed":
                self.run("DELETE FROM rings WHERE day=? AND at=? AND kind='scheduled' AND status='missed'", day, at)
            cur = self.run("INSERT OR IGNORE INTO rings(day,at,kind,label,sound,status) "
                           "VALUES(?,?,'scheduled',?,?,?)", day, at, label, sound, status)
            return cur.lastrowid if cur.rowcount == 1 else None

    def log(self, day, at, kind, label, sound="", status="done"):
        return self.run("INSERT INTO rings(day,at,kind,label,sound,status) VALUES(?,?,?,?,?,?)",
                        day, at, kind, label, sound, status).lastrowid

    def finish(self, row, status, detail=""):
        self.run("UPDATE rings SET status=?, detail=? WHERE id=?", status, detail[:300], row)

    # PIN
    def set_pin(self, pin):
        if not (pin.isascii() and pin.isdigit() and 6 <= len(pin) <= 12):
            raise ValueError("PIN must be 6 to 12 digits")
        salt = os.urandom(16)
        self.set("pin", salt.hex() + ":" + self._hash(pin, salt))

    def check_pin(self, pin):
        saved = self.get("pin")
        if not saved or not isinstance(pin, str) or len(pin) > 64:
            return False
        salt, digest = saved.split(":")
        return hmac.compare_digest(digest, self._hash(pin, bytes.fromhex(salt)))

    @staticmethod
    def _hash(pin, salt):
        return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 300000).hex()
