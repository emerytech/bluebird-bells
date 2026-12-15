"""Pure schedule logic: validation, and which bells apply to a date. No I/O."""
import re
from datetime import date, datetime

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


class Invalid(ValueError):
    """Config rejected; the message is shown to the person editing."""


def _text(value, what, limit=60):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise Invalid("%s must be 1 to %d characters" % (what, limit))
    return value.strip()


def _time(value):
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(value, fmt).strftime("%H:%M:%S")
        except (TypeError, ValueError):
            pass
    raise Invalid("Bell time %r is not valid" % (value,))


def _date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise Invalid("Date %r is not valid" % (value,))


def validate(cfg, sounds):
    """Return a normalized copy of cfg, or raise Invalid. Never partially accepts."""
    try:
        types = {}
        for tid, t in cfg["day_types"].items():
            if not ID.match(tid):
                raise Invalid("Bad schedule id %r" % tid)
            name = _text(t["name"], "Schedule name")
            bells, seen = [], set()
            for b in t["bells"]:
                at = _time(b["time"])
                if at in seen:
                    raise Invalid("%s has two bells at %s" % (name, at))
                seen.add(at)
                if b["sound"] not in sounds:
                    raise Invalid("Sound %r does not exist" % (b["sound"],))
                bells.append({"time": at, "label": _text(b["label"], "Bell label"), "sound": b["sound"]})
            types[tid] = {"name": name, "bells": sorted(bells, key=lambda b: b["time"])}

        def ref(tid):
            if tid is not None and tid not in types:
                raise Invalid("A day still uses a schedule that does not exist")
            return tid

        week = {d: ref(cfg["week"][d]) for d in DAYS}
        calendar = []
        for e in cfg["calendar"]:
            start, end = _date(e["start"]), _date(e.get("end") or e["start"])
            if end < start:
                raise Invalid("Calendar entry ends before it starts")
            calendar.append({"start": start, "end": end, "day_type": ref(e["day_type"]),
                             "note": _text(e["note"], "Calendar note")})
        calendar.sort(key=lambda e: e["start"])
        for a, b in zip(calendar, calendar[1:]):
            if b["start"] <= a["end"]:
                raise Invalid("Calendar entries overlap: %s and %s" % (a["note"], b["note"]))
        if cfg["ring_sound"] not in sounds:
            raise Invalid("Ring now sound does not exist")
        return {"school": _text(cfg["school"], "School name"), "ring_sound": cfg["ring_sound"],
                "day_types": types, "week": week, "calendar": calendar}
    except (KeyError, TypeError, AttributeError) as e:
        raise Invalid("Schedule data is incomplete (%s)" % e)


def resolve(cfg, override, day):
    """Precedence: today's override, then calendar, then weekday.

    override is None (not set), "" (no bells), or a day type id.
    """
    iso = day.isoformat()
    tid, reason = cfg["week"][DAYS[day.weekday()]], "Weekly schedule"
    for e in cfg["calendar"]:
        if e["start"] <= iso <= e["end"]:
            tid, reason = e["day_type"], e["note"]
            break
    if override is not None and (override == "" or override in cfg["day_types"]):
        tid, reason = override or None, "Changed at the front desk"
    t = cfg["day_types"].get(tid)
    return {"id": tid, "name": t["name"] if t else "No bells", "reason": reason,
            "bells": t["bells"] if t else []}


def default_config():
    """Sample schedules, assigned to no weekday: nothing rings until someone sets it up."""
    def mk(name, rows):
        return {"name": name, "bells": [{"time": t + ":00", "label": l, "sound": "chime"} for t, l in rows]}
    return {
        "school": "My School", "ring_sound": "chime",
        "day_types": {
            "regular": mk("Regular day", [("08:00", "School starts"), ("11:30", "Lunch"),
                                          ("12:00", "Lunch ends"), ("15:15", "Dismissal")]),
            "early-out": mk("Early out", [("08:00", "School starts"), ("12:30", "Dismissal")]),
            "late-start": mk("Late start", [("10:00", "School starts"), ("12:00", "Lunch"),
                                            ("12:30", "Lunch ends"), ("15:15", "Dismissal")]),
        },
        "week": {d: None for d in DAYS}, "calendar": [],
    }
