"""Build the weekly company schedule template (Sunday-Saturday, 3 platoons)."""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
PLATOONS = ["מחלקה 1", "מחלקה 2", "מחלקה 3"]
COMMANDER_ROWS = 4  # free rows for commander notes per day
OUT = "schedule/לוז_שבועי.xlsx"

thin = Side(style="thin", color="999999")
thick = Side(style="medium", color="000000")
center = Alignment(horizontal="center", vertical="center", wrap_text=True)
day_fill = PatternFill("solid", fgColor="1F4E78")
plt_fills = [PatternFill("solid", fgColor=c) for c in ("DDEBF7", "E2EFDA", "FCE4D6")]
notes_fill = PatternFill("solid", fgColor="FFF2CC")
time_fill = PatternFill("solid", fgColor="D9D9D9")
cmd_fill = PatternFill("solid", fgColor="F4B084")

# 04:00 -> 03:30 next day, every 30 minutes (48 slots)
times = [f"{(4 + i // 2) % 24:02d}:{30 * (i % 2):02d}" for i in range(48)]

wb = Workbook()
ws = wb.active
ws.title = "לוז שבועי"
ws.sheet_view.rightToLeft = True  # Hebrew: column A on the right, notes to the left

HDR1, HDR2, FIRST = 1, 2, 3
last_time_row = FIRST + len(times) - 1
cmd_hdr = last_time_row + 1
cmd_last = cmd_hdr + COMMANDER_ROWS

# time column
ws.cell(HDR1, 1, "שעה").font = Font(bold=True)
ws.merge_cells(start_row=HDR1, start_column=1, end_row=HDR2, end_column=1)
for r, t in enumerate(times, FIRST):
    c = ws.cell(r, 1, t)
    c.fill, c.font = time_fill, Font(bold=True)
ws.cell(cmd_hdr, 1, "הערות מפקד").font = Font(bold=True)
ws.merge_cells(start_row=cmd_hdr, start_column=1, end_row=cmd_last, end_column=1)
ws.cell(cmd_hdr, 1).fill = cmd_fill
ws.column_dimensions["A"].width = 9

col = 2
for day in DAYS:
    start, end = col, col + 3  # 3 platoons + notes
    ws.cell(HDR1, start, f"יום {day}")
    ws.merge_cells(start_row=HDR1, start_column=start, end_row=HDR1, end_column=end)
    h = ws.cell(HDR1, start)
    h.fill, h.font = day_fill, Font(bold=True, color="FFFFFF", size=13)
    for i, name in enumerate(PLATOONS + ["הערות"]):
        c = ws.cell(HDR2, start + i, name)
        c.font = Font(bold=True)
        c.fill = plt_fills[i] if i < 3 else notes_fill
        ws.column_dimensions[get_column_letter(start + i)].width = 20 if i < 3 else 24
    for r in range(FIRST, last_time_row + 1):
        ws.cell(r, end).fill = notes_fill
    # commander notes: one merged block across the whole day
    ws.merge_cells(start_row=cmd_hdr, start_column=start, end_row=cmd_last, end_column=end)
    ws.cell(cmd_hdr, start).alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
    col = end + 1

last_col = col - 1
for r in range(HDR1, cmd_last + 1):
    for c in range(1, last_col + 1):
        cell = ws.cell(r, c)
        if not (r >= cmd_hdr and c > 1):
            cell.alignment = center
        left = thick if (c - 2) % 4 == 0 or c == 1 else thin
        right = thick if (c - 2) % 4 == 3 or c == 1 else thin
        top = thick if r in (HDR1, cmd_hdr) else thin
        bottom = thick if r in (HDR2, cmd_last) else thin
        # in RTL the visual left edge of a day block is its last (notes) column
        cell.border = Border(left=left, right=right, top=top, bottom=bottom)
for r in range(cmd_hdr, cmd_last + 1):
    ws.row_dimensions[r].height = 22

ws.freeze_panes = ws.cell(FIRST, 2)
ws.page_setup.orientation = "landscape"
wb.save(OUT)
print("saved", OUT)
