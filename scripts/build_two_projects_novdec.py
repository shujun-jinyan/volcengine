#!/usr/bin/env python3
"""njzc-1105 / njzc3-1116 2026年11-12月账单明细。"""
import json
import subprocess
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = "njzc项目账单明细_2026年11-12月.xlsx"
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
    detail = defaultdict(dict)
    summ = defaultdict(lambda: [0.0, 0.0, 0.0, set()])
    for r in rows:
        p = r.get("Project")
        if p not in PROJECTS or r.get("Product") != "ark_open_source_llm":
            continue
        month = "11月" if r["ExpenseDate"].startswith("2026-11") else "12月"
        key = (month, r["ExpenseDate"], r.get("ConfigName") or "-", r.get("Element") or "-", r.get("Unit") or "")
        v = detail[p].setdefault(key, [0.0, 0.0, 0.0])
        v[0] += num(r.get("Count"))
        v[1] += num(r.get("OriginalBillAmount"))
        v[2] += num(r.get("PayableAmount"))
        s = summ[(p, month)]
        s[0] += num(r.get("Count"))
        s[1] += num(r.get("OriginalBillAmount"))
        s[2] += num(r.get("PayableAmount"))
        s[3].add(r["ExpenseDate"])

    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    header(ws, [("项目", 22), ("月份", 10), ("有消费天数", 12), ("Token用量(亿)", 16),
                ("原价金额(元)", 18), ("应付金额(元)", 18)])
    rn = 2
    for p in PROJECTS:
        for month in ("11月", "12月"):
            c, o, pay, days = summ.get((p, month), [0, 0, 0, set()])
            vals = [p, month, len(days), round(c / 1e5, 1), round(o, 2), round(pay, 2)]
            for i, v in enumerate(vals, 1):
                cell = ws.cell(rn, i, v)
                cell.font = BFONT
                cell.border = BORDER
                if rn % 2 == 0:
                    cell.fill = ZEBRA
                if i >= 3:
                    cell.alignment = Alignment(horizontal="right")
                    cell.number_format = "#,##0.0" if i == 4 else ("#,##0" if i == 3 else "#,##0.00")
                else:
                    cell.alignment = Alignment(horizontal="center")
            rn += 1
    for i in range(1, 7):
        cell = ws.cell(rn, i)
        cell.font = TOTFONT
        cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
    ws.cell(rn, 1, "合计")
    ws.cell(rn, 4, round(sum(v[0] for v in summ.values()) / 1e5, 1)).number_format = "#,##0.0"
    ws.cell(rn, 5, round(sum(v[1] for v in summ.values()), 2)).number_format = "#,##0.00"
    ws.cell(rn, 6, round(sum(v[2] for v in summ.values()), 2)).number_format = "#,##0.00"
    for i in (4, 5, 6):
        ws.cell(rn, i).alignment = Alignment(horizontal="right")
    note = rn + 2
    ws.merge_cells(f"A{note}:F{note}")
    ws[f"A{note}"] = "说明：12月为实时数据（截至今日，未完结），后续 T+1 滚动调整；金额为账单原价/应付口径，Token 由千tokens折算。"
    ws[f"A{note}"].font = Font(name="Arial", size=9, italic=True, color="667085")
    ws[f"A{note}"].alignment = Alignment(vertical="center", wrap_text=True)

    for p in PROJECTS:
        wsx = wb.create_sheet(p)
        header(wsx, [("月份", 10), ("日期", 12), ("模型", 22), ("计费项", 44),
                     ("用量", 16), ("单位", 10), ("原价金额(元)", 16), ("应付金额(元)", 16)])
        items = sorted(detail[p].items(), key=lambda kv: (kv[0][1], kv[0][3]))
        for i, (k, v) in enumerate(items, 2):
            vals = [k[0], k[1], k[2], k[3], round(v[0], 3), k[4], round(v[1], 4), round(v[2], 4)]
            for j, val in enumerate(vals, 1):
                cell = wsx.cell(i, j, val)
                cell.font = BFONT
                cell.border = BORDER
                if i % 2 == 0:
                    cell.fill = ZEBRA
                if j in (7, 8):
                    cell.number_format = "#,##0.00####"
                    cell.alignment = Alignment(horizontal="right")
                elif j == 5:
                    cell.number_format = "#,##0.000"
                    cell.alignment = Alignment(horizontal="right")
                elif j in (1, 2, 6):
                    cell.alignment = Alignment(horizontal="center")
        tr = len(items) + 2
        for j in range(1, 9):
            cell = wsx.cell(tr, j)
            cell.font = TOTFONT
            cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=LINE, left=LINE, right=LINE)
        wsx.cell(tr, 1, "合计")
        for j, fmt in ((5, "#,##0.000"), (7, "#,##0.00####"), (8, "#,##0.00####")):
            cell = wsx.cell(tr, j, f"=SUM({get_column_letter(j)}2:{get_column_letter(j)}{tr-1})")
            cell.number_format = fmt
            cell.alignment = Alignment(horizontal="right")
        wsx.auto_filter.ref = f"A1:H{len(items) + 1}"

    wb.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
