"""Turn a Google Calendar list_events JSON dump into build_template events.

Usage: python3 schedule/from_calendar.py dump.json week_start(YYYY-MM-DD) out.json [extra.json]

- "מחלקה N | title" -> platoon N, anything else -> "all".
- description -> notes; all-day events -> day theme.
- Times not on a half hour are rounded down (start) / up (end) and the exact
  times are added to the notes.
- Overlaps: the longer event is split around the shorter one, so blocks never collide.
- extra.json (optional): notes-only and commander entries to keep (not in the calendar).
"""
import datetime as dt
import json
import re
import sys

DAY0 = 4 * 60  # the schedule day runs 04:00 -> 03:30


def mins(t):
    return (t.hour * 60 + t.minute - DAY0) % (24 * 60)


def hhmm(m):
    m = (m + DAY0) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def sched_day(t):
    return (t - dt.timedelta(minutes=DAY0)).date()


dump, week, out = sys.argv[1], dt.date.fromisoformat(sys.argv[2]), sys.argv[3]
extra = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else []
evs = json.load(open(dump))["events"]
items, result = [], []
for e in evs:
    if e.get("status") == "cancelled":
        continue
    title = e.get("summary", "").strip()
    if "date" in e["start"]:
        d = dt.date.fromisoformat(e["start"]["date"])
        if 0 <= (d - week).days < 7:
            result.append({"day": str(d), "theme": title})
        continue
    s = dt.datetime.fromisoformat(e["start"]["dateTime"])
    t = dt.datetime.fromisoformat(e["end"]["dateTime"])
    day = sched_day(s)
    if not 0 <= (day - week).days < 7:
        continue
    m = re.match(r"מחלקה\s*([123])\s*\|\s*(.*)", title)
    platoon, title = (int(m.group(1)), m.group(2).strip()) if m else ("all", title)
    a, b = mins(s), mins(t) if sched_day(t) == day or mins(t) else 24 * 60
    if sched_day(t) > day and mins(t) != 0:
        b = 24 * 60  # runs past the end of the schedule day
    notes = [x for x in [e.get("description", "").strip(), e.get("location", "").strip()] if x]
    ra, rb = a // 30 * 30, -(-b // 30) * 30
    if (ra, rb) != (a, b):
        notes.insert(0, f"{s:%H:%M}-{t:%H:%M}")
    items.append(dict(day=str(day), platoon=platoon, a=ra, b=max(rb, ra + 30), title=title,
                      notes=" | ".join(notes)))


def cols(p):
    return {1, 2, 3} if p == "all" else {p}


# split longer events around shorter ones that share a day and a column
changed = True
while changed:
    changed = False
    for x in sorted(items, key=lambda i: i["b"] - i["a"], reverse=True):
        for y in items:
            if y is x or y["day"] != x["day"] or not cols(x["platoon"]) & cols(y["platoon"]):
                continue
            if y["a"] < x["b"] and x["a"] < y["b"] and (y["b"] - y["a"]) <= (x["b"] - x["a"]):
                items.remove(x)
                parts = [(x["a"], y["a"]), (y["b"], x["b"])]
                first = True
                for pa, pb in parts:
                    if pb > pa:
                        items.append(dict(x, a=pa, b=pb, notes=x["notes"] if first else ""))
                        first = False
                changed = True
                break
        if changed:
            break

for i in sorted(items, key=lambda i: (i["day"], i["a"])):
    ev = {"day": i["day"], "platoon": i["platoon"], "start": hhmm(i["a"]), "end": hhmm(i["b"]),
          "title": i["title"]}
    if i["notes"]:
        ev["notes"] = i["notes"]
    result.append(ev)
# a kept note that lands on an event's start row joins that event's notes
for x in extra:
    hit = next((r for r in result if "title" in r and "notes" in x and "commander" not in x
                and r["day"] == x["day"] and r["start"] == x.get("start")), None)
    if hit:
        hit["notes"] = " | ".join(filter(None, [hit.get("notes"), x["notes"]]))
    else:
        result.append(x)
json.dump(result, open(out, "w"), ensure_ascii=False, indent=1)
print(len(result), "entries")
