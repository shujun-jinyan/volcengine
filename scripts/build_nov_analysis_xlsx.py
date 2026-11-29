#!/usr/bin/env python3
"""2026-11 产品与方舟项目消费分析。"""
import json
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROWS = "data/nov_all_rows.json"
OUT = "2026年11月消费分析_产品与项目.xlsx"
ARROW = Side(style="thin", color="D9DEE7")
BORDER = Border(left=ARROW, right=ARROW, top=ARROW, bottom=ARROW)
HFILL = PatternFill("solid", fgColor="1F3B73")
HFONT = Font(name="Arial", bold=True, color="FFFFFF", size=10)
BFONT = Font(name="Arial", size=10)
ZEBRA = PatternFill("solid", fgColor="F7F9FC")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def header(ws, cols, fills):
    for i, (title, w) in enumerate(cols, 1):
        c = ws.cell(1, i, title)
        c.fill = HFILL
        c.font = HFONT
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"


def body(ws, rows, numeric_from, numeric_to, center_cols=()):
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            cell = ws.cell(r, c, v)
            cell.font = BFONT
            cell.border = BORDER
            if r % 2 == 0:
                cell.fill = ZEBRA
            if numeric_from <= c <= numeric_to:
                cell.alignment = Alignment(horizontal="right")
                cell.number_format = "#,##0.00"
            elif c in center_cols:
                cell.alignment = Alignment(horizontal="center")
    ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{1 + len(rows)}"


def main():
    rows = json.load(open(ROWS))
    wb = Workbook()

    # ===== Sheet1 产品汇总 =====
    prod = defaultdict(lambda: [0.0, 0.0, ""])
    for r in rows:
        code = r.get("Product") or "-"
        prod[code][0] += num(r.get("OriginalBillAmount"))
        prod[code][1] += num(r.get("PayableAmount"))
        if r.get("ProductZh"):
            prod[code][2] = r["ProductZh"]
    total = sum(v[1] for v in prod.values())
    ws = wb.active
    ws.title = "产品汇总"
    header(ws, [("产品代码", 26), ("产品名称", 22), ("原价金额(元)", 20), ("应付金额(元)", 20), ("应付占比", 12)], [])
    data = []
    for code, (o, p, zh) in sorted(prod.items(), key=lambda kv: -kv[1][1]):
        data.append([code, zh or "-", round(o, 2), round(p, 2), round(p / total, 6) if total else 0])
    body(ws, data, 3, 4, center_cols=(5,))
    for i in range(len(data)):
        ws.cell(2 + i, 5).number_format = "0.0%"
    tr = 2 + len(data)
    ws.cell(tr, 1, "合计").font = Font(name="Arial", bold=True, size=10)
    for c in range(1, 6):
        cell = ws.cell(tr, c)
        cell.border = Border(top=Side(style="medium", color="AAB4C5"), bottom=ARROW, left=ARROW, right=ARROW)
        cell.font = Font(name="Arial", bold=True, size=10)
    ws.cell(tr, 3, f"=SUM(C2:C{tr-1})").number_format = "#,##0.00"
    ws.cell(tr, 4, f"=SUM(D2:D{tr-1})").number_format = "#,##0.00"
    ws.cell(tr, 3).alignment = Alignment(horizontal="right")
    ws.cell(tr, 4).alignment = Alignment(horizontal="right")

    # ===== Sheet2 大模型项目每日 =====
    llm = [r for r in rows if r.get("Product") == "ark_open_source_llm"]
    daily = defaultdict(lambda: [0.0, 0.0])
    for r in llm:
        daily[(r["ExpenseDate"], r.get("Project") or "-")][0] += num(r.get("PayableAmount"))
        daily[(r["ExpenseDate"], r.get("Project") or "-")][1] += num(r.get("OriginalBillAmount"))
    ws2 = wb.create_sheet("大模型项目每日")
    header(ws2, [("日期", 12), ("项目", 24), ("应付金额(元)", 18), ("原价金额(元)", 18)], [])
    data2 = [[d, p, round(v[0], 2), round(v[1], 2)]
             for (d, p), v in sorted(daily.items(), key=lambda kv: (kv[0][0], -kv[1][0]))
             if round(v[0], 2) > 0 or round(v[1], 2) > 0]
    body(ws2, data2, 3, 4, center_cols=(1,))

    # ===== Sheet3 项目汇总 =====
    proj = defaultdict(lambda: {"days": set(), "pay": 0.0, "orig": 0.0, "peak": ("", 0.0)})
    for (d, p), (pay, o) in daily.items():
        v = proj[p]
        v["days"].add(d)
        v["pay"] += pay
        v["orig"] += o
        if pay > v["peak"][1]:
            v["peak"] = (d, pay)
    ws3 = wb.create_sheet("项目汇总")
    header(ws3, [("项目", 24), ("首日", 12), ("末次", 12), ("有消费天数", 12),
                 ("累计应付(元)", 18), ("日均应付(元)", 18), ("最高单日", 12), ("最高单日金额(元)", 20)], [])
    data3 = []
    for p, v in sorted(proj.items(), key=lambda kv: -kv[1]["pay"]):
        nd = len(v["days"])
        data3.append([p, min(v["days"]), max(v["days"]), nd, round(v["pay"], 2),
                      round(v["pay"] / nd, 2) if nd else 0, v["peak"][0], round(v["peak"][1], 2)])
    body(ws3, data3, 5, 6, center_cols=(2, 3, 4))
    for i in range(len(data3)):
        ws3.cell(2 + i, 8).number_format = "#,##0.00"
        ws3.cell(2 + i, 8).alignment = Alignment(horizontal="right")

    wb.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
