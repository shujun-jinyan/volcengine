#!/usr/bin/env python3
"""njzc-1105 / njzc3-1116 最近4天账单。"""
import json
import subprocess
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = "njzc项目近4天账单_20261129-20261202.xlsx"
DATES = ["2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02"]
PROJECTS = ["njzc-1105", "njzc3-1116"]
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


def fetch(period):
    rows, total, off = [], None, 0
    while True:
        p = subprocess.run(
            ["ve", "billing", "ListSplitBillDetail", "--BillPeriod", period,
             "--GroupPeriod", "1", "--Limit", "300", "--Offset", str(off),
             "--NeedRecordNum", "1", "--output", "json"],
            capture_output=True, text=True, timeout=300)
        res = (json.loads(p.stdout).get("Result") or {})
        batch = res.get("List") or []
        if total is None:
            total = int(res.get("Total") or 0)
        rows += batch
        if not batch or len(rows) >= total:
            break
        off += 300
    return rows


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


def main():
    rows = fetch("2026-11") + fetch("2026-12")
    detail = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))
    summary = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rows:
        d, p = r.get("ExpenseDate"), r.get("Project")
        if d not in DATES or p not in PROJECTS or r.get("Product") != "ark_open_source_llm":
            continue
        key = (r.get("ConfigName") or "-", r.get("Element") or "-", r.get("Unit") or "")
        detail[p][(d,) + key][0] += num(r.get("Count"))
        detail[p][(d,) + key][1] += num(r.get("OriginalBillAmount"))
        detail[p][(d,) + key][2] += num(r.get("PayableAmount"))
        summary[(d, p)][0] += num(r.get("Count"))
        summary[(d, p)][1] += num(r.get("OriginalBillAmount"))
        summary[(d, p)][2] += num(r.get("PayableAmount"))

    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    header(ws, [("日期", 14), ("项目", 16), ("Token用量(亿)", 18), ("原价金额(元)", 18), ("应付金额(元)", 18)])
    line_no = 2
    tot = [0.0, 0.0, 0.0]
    for d in DATES:
        for p in PROJECTS:
            cnt, orig, pay = summary.get((d, p), [0, 0, 0])
            vals = [d, p, round(cnt / 1e5, 1), round(orig, 2), round(pay, 2)]
            for c, v in enumerate(vals, 1):
                cell = ws.cell(line_no, c, v)
                cell.font = BFONT
                cell.border = BORDER
                if line_no % 2 == 0:
                    cell.fill = ZEBRA
                if c >= 3:
                    cell.alignment = Alignment(horizontal="right")
                    cell.number_format = "#,##0.0" if c == 3 else "#,##0.00"
                else:
                    cell.alignment = Alignment(horizontal="center")
            tot[0] += cnt
            tot[1] += orig
            tot[2] += pay
            line_no += 1
    for c in range(1, 6):
        cell = ws.cell(line_no, c)
        cell.font = TOTFONT
        cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
    ws.cell(line_no, 1, "合计")
    ws.cell(line_no, 2, "")
    ws.cell(line_no, 3, round(tot[0] / 1e5, 1)).number_format = "#,##0.0"
    ws.cell(line_no, 4, round(tot[1], 2)).number_format = "#,##0.00"
    ws.cell(line_no, 5, round(tot[2], 2)).number_format = "#,##0.00"
    for c in (3, 4, 5):
        ws.cell(line_no, c).alignment = Alignment(horizontal="right")
    note = line_no + 2
    ws.merge_cells(f"A{note}:E{note}")
    ws[f"A{note}"] = "说明：12-02 为当天实时数据，尚未跑完；金额为账单口径（原价/应付），Token 由千tokens折算。"
    ws[f"A{note}"].font = Font(name="Arial", size=9, italic=True, color="667085")
    ws[f"A{note}"].alignment = Alignment(vertical="center", wrap_text=True)

    for p in PROJECTS:
        wsx = wb.create_sheet(p)
        header(wsx, [("日期", 12), ("模型", 24), ("计费项", 46), ("用量", 16),
                     ("单位", 10), ("原价金额(元)", 16), ("应付金额(元)", 16)])
        items = sorted(detail[p].items(), key=lambda kv: (kv[0][0], kv[0][2]))
        for r, (k, v) in enumerate(items, 2):
            vals = [k[0], k[1], k[2], round(v[0], 3), k[3], round(v[1], 4), round(v[2], 4)]
            for c, val in enumerate(vals, 1):
                cell = wsx.cell(r, c, val)
                cell.font = BFONT
                cell.border = BORDER
                if r % 2 == 0:
                    cell.fill = ZEBRA
                if c in (6, 7):
                    cell.number_format = "#,##0.00####"
                    cell.alignment = Alignment(horizontal="right")
                elif c == 4:
                    cell.number_format = "#,##0.000"
                    cell.alignment = Alignment(horizontal="right")
                elif c in (1, 5):
                    cell.alignment = Alignment(horizontal="center")
        tr = len(items) + 2
        for c in range(1, 8):
            cell = wsx.cell(tr, c)
            cell.font = TOTFONT
            cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
        wsx.cell(tr, 1, "合计")
        for c, fmt in ((4, "#,##0.000"), (6, "#,##0.00####"), (7, "#,##0.00####")):
            cell = wsx.cell(tr, c, f"=SUM({get_column_letter(c)}2:{get_column_letter(c)}{tr-1})")
            cell.number_format = fmt
            cell.alignment = Alignment(horizontal="right")
        wsx.auto_filter.ref = f"A1:G{len(items) + 1}"

    wb.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
