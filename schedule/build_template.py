"""Build the weekly company schedule (Sunday-Saturday, 3 platoons).

Usage:
  python3 schedule/build_template.py [--week YYYY-MM-DD] [--data events.json] [--out file.xlsx]

--week : the Sunday that opens the week (default: the next Sunday).
--data : optional JSON list of events:
         {"day": "2026-12-06", "platoon": 1, "start": "06:00", "end": "09:00",
          "title": "שטח"}
         platoon may be 1/2/3 or "all". Multi-slot events are merged into one block.
         Optional extra keys: "notes" (day notes column, at the start slot)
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
TITLE = "לוז שבועי פלוגה למד"
SUBTITLE = "סיירת גולני"
COMMANDER_ROWS = 4
BLOCK = 6  # per day: time, 3 platoons, notes, spacer

thin = Side(style="thin", color="999999")
thick = Side(style="medium", color="000000")
center = Alignment(horizontal="center", vertical="center", wrap_text=True)
top_right = Alignment(horizontal="right", vertical="top", wrap_text=True)
F = lambda c: PatternFill("solid", fgColor=c)
day_fill, time_fill, notes_fill, cmd_fill = F("1F4E78"), F("D9D9D9"), F("FFF2CC"), F("F4B084")
plt_fills = [F("DDEBF7"), F("E2EFDA"), F("FCE4D6")]
event_fills = [F("9BC2E6"), F("A9D08E"), F("F4B084")]
all_fill = F("C9C9C9")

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

    ws.cell(R_TITLE, 1, TITLE).font = Font(bold=True, size=24, color="1F4E78")
    ws.cell(R_SUB, 1, SUBTITLE).font = Font(bold=True, size=16, color="385723")
    week_end = week_start + dt.timedelta(days=6)
    ws.cell(R_SUB + 1, 1, f"{week_start:%d.%m.%Y} – {week_end:%d.%m.%Y}").font = Font(size=12)
    for r in (R_TITLE, R_SUB, R_SUB + 1):
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=day_col(2) - 2)
        ws.cell(r, 1).alignment = center  # over the first two days, visible on open
    ws.row_dimensions[R_TITLE].height = 36
    ws.row_dimensions[R_SUB].height = 24

    for i, name in enumerate(DAYS):
        tc = day_col(i)
        date = week_start + dt.timedelta(days=i)
        ws.cell(R_HDR1, tc, f"יום {name}  {date:%d.%m}")
        ws.merge_cells(start_row=R_HDR1, start_column=tc, end_row=R_HDR1, end_column=tc + 4)
        h = ws.cell(R_HDR1, tc)
        h.fill, h.font = day_fill, Font(bold=True, color="FFFFFF", size=13)
        for j, label in enumerate(["שעה"] + PLATOONS + ["הערות"]):
            c = ws.cell(R_HDR2, tc + j, label)
            c.font = Font(bold=True)
            c.fill = time_fill if j == 0 else plt_fills[j - 1] if j < 4 else notes_fill
        widths = [8, 18, 18, 18, 22, 3]
        for j, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(tc + j)].width = w
        for k, t in enumerate(TIMES):
            r = R_FIRST + k
            c = ws.cell(r, tc, t)
            c.fill, c.font = time_fill, Font(bold=True)
            ws.cell(r, tc + 4).fill = notes_fill
        for r in range(R_HDR1, R_LAST + 1):
            for c in range(tc, tc + 5):
                ws.cell(r, c).alignment = center
                ws.cell(r, c).border = Border(left=thin, right=thin, top=thin, bottom=thin)
        # commander notes
        lab = ws.cell(R_CMD, tc, "הערות מפקד")
        lab.fill, lab.font, lab.alignment = cmd_fill, Font(bold=True), center
        ws.merge_cells(start_row=R_CMD, start_column=tc, end_row=R_CMD_END, end_column=tc)
        ws.merge_cells(start_row=R_CMD, start_column=tc + 1, end_row=R_CMD_END, end_column=tc + 4)
        ws.cell(R_CMD, tc + 1).alignment = top_right
        for r in range(R_CMD, R_CMD_END + 1):
            for c in range(tc, tc + 5):
                ws.cell(r, c).border = Border(left=thin, right=thin, top=thin, bottom=thin)
        box(ws, R_HDR1, tc, R_CMD_END, tc + 4)
        box(ws, R_HDR2, tc, R_HDR2, tc + 4)
        box(ws, R_CMD, tc, R_CMD_END, tc + 4)

    for r in range(R_CMD, R_CMD_END + 1):
        ws.row_dimensions[r].height = 22

    for ev in events:
        add_event(ws, week_start, ev)

    ws.freeze_panes = ws.cell(R_FIRST, 1)
    ws.page_setup.orientation = "landscape"
    return wb


def add_event(ws, week_start, ev):
    d = (dt.date.fromisoformat(ev["day"]) - week_start).days
    if not 0 <= d < 7:
        raise ValueError(f"{ev['day']} is outside the week")
    tc = day_col(d)
    if "commander" in ev:
        ws.cell(R_CMD, tc + 1, ev["commander"])
        return
    r1 = R_FIRST + slot(ev["start"])
    end = slot(ev["end"]) if ev.get("end") else slot(ev["start"]) + 1
    if end <= slot(ev["start"]):
        end = len(TIMES)
    r2 = R_FIRST + end - 1
    p = ev.get("platoon", "all")
    if p == "all":
        c1, c2, fill = tc + 1, tc + 3, all_fill
    else:
        c1 = c2 = tc + int(p)
        fill = event_fills[int(p) - 1]
    text = f"{ev['title']}\n{ev['start']}–{ev.get('end', '')}".strip("–")
    ws.cell(r1, c1, text)
    if (r1, c1) != (r2, c2):
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            ws.cell(r, c).fill = fill
    ws.cell(r1, c1).font = Font(bold=True)
    ws.cell(r1, c1).alignment = center
    box(ws, r1, c1, r2, c2, Side(style="thin", color="000000"))
    if ev.get("notes"):
        ws.cell(r1, tc + 4, ev["notes"])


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
