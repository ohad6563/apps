"""Export a week's events JSON to an .ics file for import into Google Calendar.

Usage: python3 schedule/export_ics.py schedule/week50_events.json "schedule/לוז_שבוע_50.ics"
Platoon events are prefixed with the platoon ("מחלקה 1 | ..."); company events have no prefix.
Notes go into the event description; a day theme becomes an all-day event. Times after midnight fall on the next calendar date.
"""
import datetime as dt
import hashlib
import json
import sys

TZ = "Asia/Jerusalem"


def when(day, hhmm):
    d = dt.date.fromisoformat(day)
    h, m = map(int, hhmm.split(":"))
    if h < 4:  # schedule day runs 04:00-03:59
        d += dt.timedelta(days=1)
    return dt.datetime(d.year, d.month, d.day, h, m)


def esc(s):
    return s.replace("\\", "\\\\").replace(";", r"\;").replace(",", "\\,").replace("\n", "\\n")


def main(src, out):
    events = json.load(open(src, encoding="utf-8"))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//plugat-lamed//schedule//HE",
             "CALSCALE:GREGORIAN", f"X-WR-TIMEZONE:{TZ}"]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    n = 0
    for ev in events:
        if "theme" in ev:  # day theme -> all-day event, like the existing calendar
            d = dt.date.fromisoformat(ev["day"])
            uid = hashlib.sha1(f"{ev['day']}|theme|{ev['theme']}".encode()).hexdigest()
            lines += ["BEGIN:VEVENT", f"UID:{uid}@plugat-lamed", f"DTSTAMP:{stamp}",
                      f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                      f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}",
                      f"SUMMARY:{esc(ev['theme'])}", "END:VEVENT"]
            n += 1
            continue
        if not ev.get("title") or "start" not in ev:
            continue  # notes-only, commander notes, themes, reserved slots
        start = when(ev["day"], ev["start"])
        end = when(ev["day"], ev["end"]) if ev.get("end") else start + dt.timedelta(minutes=30)
        p = ev.get("platoon", "all")
        title = ev["title"] if p == "all" else f"מחלקה {p} | {ev['title']}"
        uid = hashlib.sha1(f"{ev['day']}|{p}|{ev['start']}|{ev['title']}".encode()).hexdigest()
        lines += ["BEGIN:VEVENT", f"UID:{uid}@plugat-lamed", f"DTSTAMP:{stamp}",
                  f"DTSTART;TZID={TZ}:{start:%Y%m%dT%H%M%S}",
                  f"DTEND;TZID={TZ}:{end:%Y%m%dT%H%M%S}",
                  f"SUMMARY:{esc(title)}"]
        if ev.get("notes"):
            lines.append(f"DESCRIPTION:{esc(ev['notes'])}")
        lines.append("END:VEVENT")
        n += 1
    lines.append("END:VCALENDAR")
    open(out, "w", encoding="utf-8", newline="").write("\r\n".join(lines) + "\r\n")
    print(f"wrote {n} events to {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
