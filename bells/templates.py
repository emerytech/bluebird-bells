"""Ready-made schedules a school can add from Settings. Pure data, no I/O.

Adding a template only fills in the draft on screen; nothing rings until
someone saves it. A sound the PC does not have falls back to the Ring now sound.
"""


def _bells(sound, times):
    return [{"time": t + ":00", "label": "Bell", "sound": sound} for t in times.split()]


# Northeast Nodaway R-V, copied from its Bell Commander day schedules on 2026-12-18.
_NEN = {
    "id": "nen", "name": "Northeast Nodaway R-V",
    "day_types": {
        "nen-normal": {"name": "Normal Day Bells", "bells": _bells("arpeggio", (
            "07:50 08:00 08:03 08:57 09:00 09:51 09:54 10:45 10:48 11:39 11:42 "
            "12:02 12:05 12:26 12:56 12:59 13:50 13:53 14:44 14:47 15:06"))},
        "nen-career": {"name": "Career Day", "bells": _bells("arpeggio", (
            "07:50 08:00 08:03 08:10 08:15 08:35 08:40 09:00 09:05 09:25 09:30 09:50 09:55 "
            "10:15 10:20 10:40 10:45 11:39 11:42 11:45 12:02 12:05 12:26 12:56 12:59 "
            "13:50 13:53 14:44 14:47 15:10"))},
        "nen-holidays": {"name": "Holidays", "bells": _bells("hohohosleighbells", (
            "07:50 08:00 08:03 08:57 09:00 09:51 09:54 10:45 10:48 11:39 11:42 11:45 "
            "12:02 12:05 12:26 12:56 12:59 13:50 13:53 14:44 14:47 15:10"))},
        "nen-dismissal": {"name": "Dismissal bells only", "bells": _bells("arpeggio", "15:10")},
    },
    "week": {"mon": "nen-normal", "tue": "nen-normal", "wed": "nen-normal",
             "thu": "nen-normal", "fri": "nen-normal", "sat": None, "sun": None},
}

TEMPLATES = [_NEN]
