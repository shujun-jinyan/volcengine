#!/usr/bin/env python3
"""灵通 1-8 项目 2026年10-12月账单。"""
import json
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = "灵通项目账单_2026年10-12月.xlsx"
PERIODS = [("2026-10", "10月"), ("2026-11", "11月"), ("2026-12", "12月")]
PROJECTS = [
    ("ttlt-1105", "灵通1"),
    ("lt2-1106", "灵通2"),
    ("lt3", "灵通3"),
    ("lt4", "灵通4"),
    ("lt5", "灵通5"),
    ("lt6", "灵通6"),
    ("lt7", "灵通7"),
    ("lt8-1118", "灵通8"),
]
PID2NAME = dict(PROJECTS)
LINE = Side(style="thin", color="D9DEE7")
BORDER = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)
HFILL = PatternFill("solid", fgColor="1F3B73")
HFONT = Font(name="Arial", bold=True, color="FFFFFF", size=10)
BFONT = Font(name="Arial", size=10)
ZEBRA = PatternFill("solid", fgColor="F7F9FC")
TOTFONT = Font(name="Arial", bold=True, size=10)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def header(ws, cols):
    for i, (t, w) in enumerate(cols, 1):
        c = ws.cell(1, i, t)
        c.fill = HFILL
        c.font = HFONT
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"


def add_total(ws, nrows, sum_cols, ncols):
    tr = nrows + 2
    for c in range(1, ncols + 1):
        cell = ws.cell(tr, c)
        cell.font = TOTFONT
        cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
    ws.cell(tr, 1, "合计")
    for c in sum_cols:
        cell = ws.cell(tr, c, f"=SUM({get_column_letter(c)}2:{get_column_letter(c)}{nrows + 1})")
        cell.number_format = "#,##0.00####"
        cell.alignment = Alignment(horizontal="right")


def main():
    data = {}
    for per, _ in PERIODS:
        rows = json.load(open(f"data/all_{per}.json"))
        sel = [r for r in rows if r.get("Project") in PID2NAME]
        agg = defaultdict(lambda: [0.0, 0.0])
        for r in sel:
            key = (r.get("ExpenseDate"), r.get("Project"), r.get("ConfigName") or "-",
                   r.get("Element") or "-", r.get("Unit") or "")
            agg[key][0] += num(r.get("Count"))
            agg[key][1] += num(r.get("OriginalBillAmount"))
        items = []
        for (d, p, model, elem, unit), (cnt, orig) in agg.items():
            pay = 0.0
            items.append([d, PID2NAME[p], model, elem, round(cnt, 3), unit, round(orig, 4), None])
        # 应付按同一 key 再汇总一次
        paymap = defaultdict(float)
        for r in sel:
            key = (r.get("ExpenseDate"), r.get("Project"), r.get("ConfigName") or "-",
                   r.get("Element") or "-", r.get("Unit") or "")
            paymap[key] += num(r.get("PayableAmount"))
        for it in items:
            k = (it[0], next(p for p, n in PID2NAME.items() if n == it[1]), it[2], it[3], it[5])
            it[7] = round(paymap[k], 4)
        items.sort(key=lambda x: (x[0], x[1], x[3]))
        data[per] = items

    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    header(ws, [("项目", 14), ("项目ID", 16),
                ("10月原价", 14), ("10月应付", 14),
                ("11月原价", 14), ("11月应付", 14),
                ("12月原价", 14), ("12月应付", 14),
                ("合计原价", 14), ("合计应付", 14), ("备注", 26)])
    sums = {}
    for per, _ in PERIODS:
        for it in data[per]:
            p = it[1]
            s = sums.setdefault(p, [0.0, 0.0, 0.0])  # orig, pay, month dispose
    rows_out = []
    for pid, name in PROJECTS:
        o10 = sum(i[6] for i in data["2026-10"] if i[1] == name)
        p10 = sum(i[7] for i in data["2026-10"] if i[1] == name)
        o11 = sum(i[6] for i in data["2026-11"] if i[1] == name)
        p11 = sum(i[7] for i in data["2026-11"] if i[1] == name)
        o12 = sum(i[6] for i in data["2026-12"] if i[1] == name)
        p12 = sum(i[7] for i in data["2026-12"] if i[1] == name)
        note = "" if (o10 + o11 + o12) else "账单中无该项目消费记录"
        rows_out.append([name, pid, round(o10, 2), round(p10, 2), round(o11, 2), round(p11, 2),
                         round(o12, 2), round(p12, 2), round(o10 + o11 + o12, 2),
                         round(p10 + p11 + p12, 2), note])
    for r, row in enumerate(rows_out, 2):
        for c, v in enumerate(row, 1):
            cell = ws.cell(r, c, v)
            cell.font = BFONT
            cell.border = BORDER
            if r % 2 == 0:
                cell.fill = ZEBRA
            if c in (3, 4, 5, 6, 7, 8, 9, 10):
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right")
            elif c in (1, 2):
                cell.alignment = Alignment(horizontal="center")
    tr = len(rows_out) + 2
    ws.cell(tr, 1, "合计").font = TOTFONT
    for c in range(1, 12):
        cell = ws.cell(tr, c)
        cell.font = TOTFONT
        cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
    for c in (3, 4, 5, 6, 7, 8, 9, 10):
        cell = ws.cell(tr, c, f"=SUM({get_column_letter(c)}2:{get_column_letter(c)}{tr-1})")
        cell.number_format = "#,##0.00"
        cell.alignment = Alignment(horizontal="right")
    note_row = tr + 2
    ws.merge_cells(f"A{note_row}:K{note_row}")
    ws[f"A{note_row}"] = ("说明：10月灵通各项目尚未开通，无账单；12月为 12-01~12-02 实时数据，后续会滚动调整；"
                          "灵通3/5/6/7 在账单中查无此项目。金额含原价与应付两种口径。")
    ws[f"A{note_row}"].font = Font(name="Arial", size=9, italic=True, color="667085")
    ws[f"A{note_row}"].alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[note_row].height = 34

    proj_items = defaultdict(list)
    for per, label in PERIODS:
        for it in data[per]:
            proj_items[it[1]].append([label, it[0], it[2], it[3], it[4], it[5], it[6], it[7]])

    for pid, name in PROJECTS:
        wsx = wb.create_sheet(name)
        header(wsx, [("月份", 10), ("日期", 12), ("模型", 26), ("计费项", 46),
                     ("用量", 16), ("单位", 10), ("原价金额(元)", 16), ("应付金额(元)", 16)])
        items = sorted(proj_items.get(name, []), key=lambda x: (x[1], x[3]))
        for r, it in enumerate(items, 2):
            for c, v in enumerate(it, 1):
                wsx.cell(r, c, v)
        for r in range(2, 2 + len(items)):
            for c in range(1, 9):
                cell = wsx.cell(r, c)
                cell.font = BFONT
                cell.border = BORDER
                if r % 2 == 0:
                    cell.fill = ZEBRA
                if c in (7, 8):
                    cell.number_format = "#,##0.00####"
                    cell.alignment = Alignment(horizontal="right")
                elif c == 5:
                    cell.number_format = "#,##0.000"
                    cell.alignment = Alignment(horizontal="right")
                elif c in (1, 2, 6):
                    cell.alignment = Alignment(horizontal="center")
        if items:
            wsx.auto_filter.ref = f"A1:H{len(items) + 1}"
            add_total(wsx, len(items), (5, 7, 8), 8)
        else:
            wsx.merge_cells("A2:H2")
            wsx["A2"] = "该项目的账单中无消费记录"
            wsx["A2"].font = Font(name="Arial", size=10, italic=True, color="667085")
            wsx["A2"].alignment = Alignment(horizontal="center", vertical="center")

    wb.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
