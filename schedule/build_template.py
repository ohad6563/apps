"""Build the weekly company schedule (Sunday-Saturday, 3 platoons).

Usage:
  python3 schedule/build_template.py [--week YYYY-MM-DD] [--data events.json] [--out file.xlsx]

--week : the Sunday that opens the week (default: the next Sunday).
--data : optional JSON list of events:
         {"day": "2026-12-06", "platoon": 1, "start": "06:00", "end": "09:00",
          "title": "שטח"}
         platoon may be 1/2/3 or "all". Multi-slot events are merged into one block.
         Optional extra keys: "notes" (day notes column, at the start slot);
         an entry with only "day", "start" and "notes" adds a note without an event;
         {"day": ..., "theme": "יום נראות בסיס"} adds the day theme to its header
         and {"day": ..., "commander": "..."} for the commander notes of that day.
"""
import argparse
import datetime as dt
import json

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
PLATOONS = ["מחלקה 1", "מחלקה 2", "מחלקה 3"]
TITLE = "לוז שבועי – פלוגה ל'"
SUBTITLE = "סיירת גולני"
COMMANDER_ROWS = 5
BLOCK = 6  # per day: time, 3 platoons, notes, spacer

FONT = "Arial"
thin = Side(style="thin", color="A6A6A6")
dot = Side(style="hair", color="BFBFBF")
hour = Side(style="thin", color="595959")
thick = Side(style="medium", color="1E2617")
center = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
top_right = Alignment(horizontal="right", vertical="top", wrap_text=True, readingOrder=2)
F = lambda c: PatternFill("solid", fgColor=c)
A = lambda **k: Font(name=FONT, **k)

# military palette: olive drab / khaki, Golani green & yellow accents
OLIVE_DARK, GOLANI_GREEN, GOLANI_YELLOW = "28331C", "2F5A1F", "F2C200"
title_fill, day_fill = F(OLIVE_DARK), F(GOLANI_GREEN)
time_fill, time_fill_alt = F("3A4530"), F("4A5640")
hdr_fill, notes_fill, notes_fill_alt = F("D9D3B8"), F("F4F1E4"), F("ECE8D6")
row_fill, row_fill_alt = F("FFFFFF"), F("F3F3EE")
cmd_fill, cmd_body = F("7A5C2E"), F("FAF7EC")
event_fills = [F("6B7F3A"), F("8C7354"), F("4F6D7A")]   # olive / khaki-brown / slate
all_fill = F(GOLANI_YELLOW)
meal_fill = F("5B7FA6")  # meals (titles starting with "ארוחת") get their own band

TIMES = [f"{(4 + i // 2) % 24:02d}:{30 * (i % 2):02d}" for i in range(48)]  # 04:00 -> 03:30

R_TITLE, R_SUB, R_HDR1, R_HDR2 = 1, 2, 4, 5
R_FIRST = 6
R_LAST = R_FIRST + len(TIMES) - 1
R_CMD = R_LAST + 1
R_CMD_END = R_CMD + COMMANDER_ROWS - 1


def slot(t):
    """Row index for HH:MM (04:00 is first slot; times after midnight continue the day)."""
    h, m = map(int, t.split(":"))
    mins = (h * 60 + m - 4 * 60) % (24 * 60)
    return mins // 30


def day_col(i):
    return 1 + i * BLOCK  # time column of day i


def box(ws, r1, c1, r2, c2, side=thick):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            b = ws.cell(r, c).border
            ws.cell(r, c).border = Border(
                top=side if r == r1 else b.top, bottom=side if r == r2 else b.bottom,
                right=side if c == c1 else b.right, left=side if c == c2 else b.left)


def build(week_start, events=()):
    wb = Workbook()
    ws = wb.active
    ws.title = "לוז שבועי"
    ws.sheet_view.rightToLeft = True
    last_col = day_col(6) + 4

    week_end = week_start + dt.timedelta(days=6)
    hdr_end = day_col(2) - 2  # banner over the first two days so it is visible on open
    banner = [(R_TITLE, TITLE, A(bold=True, size=22, color=GOLANI_YELLOW), 38),
              (R_SUB, SUBTITLE, A(bold=True, size=14, color="FFFFFF"), 24),
              (R_SUB + 1, f"{week_start:%d.%m.%Y} – {week_end:%d.%m.%Y}   |   שבוע {af_week(week_start)}",
               A(bold=True, size=11, color=GOLANI_YELLOW), 20)]
    for r, text, font, height in banner:
        c = ws.cell(r, 1, text)
        c.font, c.fill, c.alignment = font, title_fill, center
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=hdr_end)
        ws.row_dimensions[r].height = height
    box(ws, R_TITLE, 1, R_SUB + 1, hdr_end, Side(style="thick", color=GOLANI_YELLOW))
    # classification marking + legend, to the left of the banner
    lc = day_col(2) + 1  # wide platoon columns of day 3
    c = ws.cell(R_TITLE, lc, "בלמ\"ס")
    c.font, c.alignment = A(bold=True, size=14, color="C00000"), center
    ws.merge_cells(start_row=R_TITLE, start_column=lc, end_row=R_TITLE, end_column=lc + 1)
    ws.cell(R_SUB, lc - 1, "מקרא:").font = A(bold=True, size=10)
    legend = [("מחלקה 1", event_fills[0], "FFFFFF"), ("מחלקה 2", event_fills[1], "FFFFFF"),
              ("מחלקה 3", event_fills[2], "FFFFFF"), ("כלל הפלוגה", all_fill, "000000"),
              ("ארוחות", meal_fill, "FFFFFF")]
    for k, (label, fill, fc) in enumerate(legend):
        c = ws.cell(R_SUB + k // 3, lc + k % 3, label)
        c.fill, c.font, c.alignment = fill, A(bold=True, size=9, color=fc), center
        c.border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for i, name in enumerate(DAYS):
        tc = day_col(i)
        date = week_start + dt.timedelta(days=i)
        ws.cell(R_HDR1, tc, f"יום {name}  {date:%d.%m}")
        ws.merge_cells(start_row=R_HDR1, start_column=tc, end_row=R_HDR1, end_column=tc + 4)
        h = ws.cell(R_HDR1, tc)
        h.fill, h.font = day_fill, A(bold=True, color=GOLANI_YELLOW, size=13)
        for j, label in enumerate(["שעה"] + PLATOONS + ["הערות"]):
            c = ws.cell(R_HDR2, tc + j, label)
            c.font = A(bold=True, size=10, color="FFFFFF" if j == 0 else "1E2617")
            c.fill = time_fill if j == 0 else hdr_fill
        widths = [7, 17, 17, 17, 20, 2]
        for j, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(tc + j)].width = w
        for k, t in enumerate(TIMES):
            r = R_FIRST + k
            alt = (k // 2) % 2  # shade alternate hours
            c = ws.cell(r, tc, t)
            c.fill = time_fill_alt if alt else time_fill
            c.font = A(bold=k % 2 == 0, size=9, color="FFFFFF" if k % 2 == 0 else "D9D3B8")
            for j in range(1, 5):
                ws.cell(r, tc + j).fill = (notes_fill_alt if alt else notes_fill) if j == 4 else \
                    (row_fill_alt if alt else row_fill)
                ws.cell(r, tc + j).font = A(size=10)
            top = hour if k % 2 == 0 else dot
            for j in range(5):
                ws.cell(r, tc + j).border = Border(left=thin, right=thin, top=top, bottom=thin if k % 2 else dot)
        for r in range(R_HDR1, R_LAST + 1):
            for c in range(tc, tc + 5):
                ws.cell(r, c).alignment = center
        for r in (R_HDR1, R_HDR2):
            for c in range(tc, tc + 5):
                ws.cell(r, c).border = Border(left=thin, right=thin, top=thin, bottom=thin)
        # commander notes
        lab = ws.cell(R_CMD, tc, "הערות מפקד")
        lab.fill, lab.font, lab.alignment = cmd_fill, A(bold=True, size=10, color="FFFFFF"), center
        ws.merge_cells(start_row=R_CMD, start_column=tc, end_row=R_CMD_END, end_column=tc)
        ws.merge_cells(start_row=R_CMD, start_column=tc + 1, end_row=R_CMD_END, end_column=tc + 4)
        ws.cell(R_CMD, tc + 1).alignment = top_right
        ws.cell(R_CMD, tc + 1).font = A(size=10)
        for r in range(R_CMD, R_CMD_END + 1):
            for c in range(tc, tc + 5):
                ws.cell(r, c).border = Border(left=thin, right=thin, top=thin, bottom=thin)
                if c > tc:
                    ws.cell(r, c).fill = cmd_body
        box(ws, R_HDR1, tc, R_CMD_END, tc + 4)
        box(ws, R_HDR2, tc, R_HDR2, tc + 4)
        box(ws, R_CMD, tc, R_CMD_END, tc + 4)

    for r in range(R_FIRST, R_LAST + 1):
        ws.row_dimensions[r].height = 16
    for r in range(R_CMD, R_CMD_END + 1):
        ws.row_dimensions[r].height = 22
    ws.sheet_view.showGridLines = False

    NOTES.clear()
    for ev in events:
        add_event(ws, week_start, ev)
    place_notes(ws)

    ws.freeze_panes = ws.cell(R_FIRST, 1)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return wb


NOTES = {}  # notes column -> {start row: (text, preferred end row, exclusive)}


def place_notes(ws):
    """Write notes; stretch each over the rows below it, until the next note or its event ends."""
    for col, notes in NOTES.items():
        rows = sorted(notes)
        for i, r in enumerate(rows):
            text, want = notes[r]
            nxt = rows[i + 1] if i + 1 < len(rows) else R_LAST + 1
            end = min(want, nxt, R_LAST + 1) - 1
            c = ws.cell(r, col, text)
            c.font = A(size=9, italic=True)
            c.alignment = center
            if end > r:
                ws.merge_cells(start_row=r, start_column=col, end_row=end, end_column=col)
                box(ws, r, col, end, col, thin)


def add_event(ws, week_start, ev):
    d = (dt.date.fromisoformat(ev["day"]) - week_start).days
    if not 0 <= d < 7:
        raise ValueError(f"{ev['day']} is outside the week")
    tc = day_col(d)
    if "theme" in ev:  # day theme ("כללי"), shown in the day header
        h = ws.cell(R_HDR1, tc)
        h.value = f"{h.value}  |  {ev['theme']}"
        return
    if "commander" in ev:
        ws.cell(R_CMD, tc + 1, ev["commander"])
        return
    r1 = R_FIRST + slot(ev["start"])
    if "title" not in ev:  # notes-only entry
        NOTES.setdefault(tc + 4, {})[r1] = (ev["notes"], r1 + 2)
        return
    end = slot(ev["end"]) if ev.get("end") else slot(ev["start"]) + 1
    if end <= slot(ev["start"]):
        end = len(TIMES)
    r2 = R_FIRST + end - 1
    p = ev.get("platoon", "all")
    meal = ev["title"].startswith("ארוחת")
    if p == "all":
        c1, c2, fill = tc + 1, tc + 3, meal_fill if meal else all_fill
    else:
        c1 = c2 = tc + int(p)
        fill = meal_fill if meal else event_fills[int(p) - 1]
    ws.cell(r1, c1, ev["title"])
    if (r1, c1) != (r2, c2):
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            ws.cell(r, c).fill = fill
    ws.cell(r1, c1).font = A(bold=True, size=10, color="000000" if p == "all" and not meal else "FFFFFF")
    ws.cell(r1, c1).alignment = center
    box(ws, r1, c1, r2, c2, Side(style="medium", color="1E2617"))
    if ev.get("notes"):
        NOTES.setdefault(tc + 4, {})[r1] = (ev["notes"], max(r2, r1 + 1) + 1)


def af_week(d):
    """Air Force week number: weeks run Sunday-Saturday, week 1 is the week holding Jan 1."""
    sat = d + dt.timedelta(days=(5 - d.weekday()) % 7)  # Saturday closing d's week
    jan1 = dt.date(sat.year, 1, 1)
    w1 = jan1 - dt.timedelta(days=(jan1.weekday() + 1) % 7)  # Sunday on/before Jan 1
    return (d - w1).days // 7 + 1


def next_sunday(today=None):
    today = today or dt.date.today()
    return today + dt.timedelta(days=(6 - today.weekday()) % 7)  # weekday(): Sun=6


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=dt.date.fromisoformat)
    ap.add_argument("--data")
    ap.add_argument("--out", default="schedule/לוז_שבועי.xlsx")
    a = ap.parse_args()
    week = a.week or next_sunday()
    if week.weekday() != 6:
        raise SystemExit("--week must be a Sunday")
    events = json.load(open(a.data, encoding="utf-8")) if a.data else []
    build(week, events).save(a.out)
    print("saved", a.out, "week of", week)
