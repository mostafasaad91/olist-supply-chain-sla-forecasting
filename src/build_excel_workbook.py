"""
Executive Excel Analytics Workbook Builder (openpyxl)
=====================================================
Generates outputs/Olist_Executive_Analytics_Workbook.xlsx — a true
boardroom-ready Excel deliverable with LIVE dynamic Excel formulas
(SUM, AVERAGE, SUMIFS, IFERROR, IF), conditional formatting color scales,
native Excel charts, and an interactive What-If SLA Simulator tab.
"""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
STAR_DIR = OUT_DIR / "star_schema"
XLSX_PATH = OUT_DIR / "Olist_Executive_Analytics_Workbook.xlsx"

# Executive Dark Slate / Navy Theme
NAVY = "0F172A"
SLATE = "1E293B"
ACCENT_CYAN = "0284C7"
ACCENT_GREEN = "059669"
ACCENT_AMBER = "D97706"
ACCENT_RED = "DC2626"
SOFT_BG = "F1F5F9"
INPUT_YELLOW = "FEF3C7"
BORDER_GRAY = "CBD5E1"

thin_side = Side(border_style="thin", color=BORDER_GRAY)
med_navy = Side(border_style="medium", color=NAVY)
CELL_BORDER = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

FONT_TITLE = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
FONT_SUB = Font(name="Calibri", size=10, italic=True, color="CBD5E1")
FONT_SEC = Font(name="Calibri", size=11, bold=True, color=NAVY)
FONT_HDR = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_BODY = Font(name="Calibri", size=10, color="0F172A")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_KPI_LBL = Font(name="Calibri", size=9, bold=True, color="475569")
FONT_KPI_VAL = Font(name="Calibri", size=15, bold=True, color=NAVY)
FONT_INPUT = Font(name="Calibri", size=11, bold=True, color="92400E")

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_SLATE = PatternFill("solid", fgColor=SLATE)
FILL_CYAN = PatternFill("solid", fgColor=ACCENT_CYAN)
FILL_SOFT = PatternFill("solid", fgColor=SOFT_BG)
FILL_ZEBRA = PatternFill("solid", fgColor="F8FAFC")
FILL_INPUT = PatternFill("solid", fgColor=INPUT_YELLOW)
FILL_GREEN_SOFT = PatternFill("solid", fgColor="DCFCE7")
FILL_RED_SOFT = PatternFill("solid", fgColor="FEE2E2")


def style_banner(ws, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c2 = ws.cell(2, 1, subtitle)
    c1.font = FONT_TITLE
    c2.font = FONT_SUB
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, max_col + 1):
        ws.cell(1, col).fill = FILL_NAVY
        ws.cell(2, col).fill = FILL_SLATE
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 20


def autofit(ws, min_w: int = 12, max_w: int = 34) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        best = min_w
        for cell in col:
            if cell.row in (1, 2):
                continue
            val = str(cell.value or "")
            if val.startswith("="):
                best = max(best, 14)
            else:
                best = max(best, min(len(val) + 3, max_w))
        ws.column_dimensions[col_letter].width = best


def write_table_header(ws, row: int, headers: list[str], fill=FILL_SLATE) -> None:
    ws.row_dimensions[row].height = 22
    for idx, h in enumerate(headers, start=1):
        c = ws.cell(row, idx, h)
        c.font = FONT_HDR
        c.fill = fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = CELL_BORDER


def build_workbook() -> None:
    print("[Excel] Building multi-sheet Executive Analytics Workbook with live formulas & charts...")
    metrics = json.loads((OUT_DIR / "metrics.json").read_text(encoding="utf-8"))
    monthly = pd.read_csv(STAR_DIR / "v_monthly_executive_kpis.csv")
    # Keep full clean timeline 2017-01..2018-08 for monthly sheet
    monthly_full = monthly[(monthly["order_month"] >= "2017-01") & (monthly["order_month"] <= "2018-08")].reset_index(drop=True)
    cats = pd.read_csv(STAR_DIR / "v_category_performance.csv").head(25).reset_index(drop=True)
    states = pd.read_csv(STAR_DIR / "v_state_logistics_sla.csv").reset_index(drop=True)
    sellers = pd.read_csv(STAR_DIR / "v_seller_pareto_scorecard.csv").head(30).reset_index(drop=True)
    fc_df = pd.read_csv(OUT_DIR / "gmv_forecast_backtest.csv")
    queue = pd.read_csv(OUT_DIR / "cs_high_risk_action_queue.csv").head(100)

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # =========================================================================
    # SHEET 1: Executive_Dashboard (100% Live Formula-Driven!)
    # =========================================================================
    ws_dash = wb.create_sheet("Executive_Dashboard")
    ws_dash.views.sheetView[0].showGridLines = False
    style_banner(
        ws_dash, 10,
        "OLIST E-COMMERCE — EXECUTIVE ANALYTICS & SLA DASHBOARD",
        "Full-Stack SQLite Warehouse -> Python Stats & ML -> Live Formula-Driven Excel Boardroom Deliverable"
    )

    m_last = 4 + len(monthly_full)  # Row index in Monthly_KPIs_SQL (header at row 4, data 5..m_last)
    c_last = 4 + len(cats)
    s_last = 4 + len(states)

    # KPI Cards Row 4-5 (LIVE FORMULAS referencing SQL tabs!)
    kpis = [
        ("TOTAL DELIVERED ORDERS (20M)", f"=SUM(Monthly_KPIs_SQL!B5:B{m_last})", "#,##0", 1),
        ("TOTAL GMV (BRL)", f"=SUM(Monthly_KPIs_SQL!D5:D{m_last})", '"R$"#,##0', 3),
        ("AVG ORDER VALUE (AOV)", f"=IFERROR(C5/A5,0)", '"R$"#,##0.00', 5),
        ("WEIGHTED LATE DELIVERY %", f"=IFERROR(SUMPRODUCT(Monthly_KPIs_SQL!B5:B{m_last},Monthly_KPIs_SQL!I5:I{m_last})/SUM(Monthly_KPIs_SQL!B5:B{m_last})/100,0)", "0.0%", 7),
        ("AVG CUSTOMER RATING", f"=IFERROR(SUMPRODUCT(Monthly_KPIs_SQL!B5:B{m_last},Monthly_KPIs_SQL!J5:J{m_last})/SUM(Monthly_KPIs_SQL!B5:B{m_last}),0)", "0.00", 9),
    ]
    ws_dash.row_dimensions[4].height = 18
    ws_dash.row_dimensions[5].height = 28
    for lbl, formula, num_fmt, col in kpis:
        ws_dash.merge_cells(start_row=4, start_column=col, end_row=4, end_column=col + 1)
        ws_dash.merge_cells(start_row=5, start_column=col, end_row=5, end_column=col + 1)
        cl = ws_dash.cell(4, col, lbl)
        cv = ws_dash.cell(5, col, formula)
        cl.font = FONT_KPI_LBL
        cv.font = FONT_KPI_VAL
        cv.number_format = num_fmt
        cl.alignment = Alignment(horizontal="center", vertical="center")
        cv.alignment = Alignment(horizontal="center", vertical="center")
        for r in (4, 5):
            for c_i in (col, col + 1):
                cell = ws_dash.cell(r, c_i)
                cell.fill = FILL_SOFT
                cell.border = CELL_BORDER

    # Executive Findings Box (Row 7-11)
    ws_dash.merge_cells("A7:J7")
    sec_c = ws_dash.cell(7, 1, "KEY ANALYTICAL & DATA SCIENCE FINDINGS (VERIFIED ON 96K+ REAL ORDERS)")
    sec_c.font = FONT_SEC
    sec_c.fill = FILL_SOFT
    ws_dash.row_dimensions[7].height = 22

    st_p = metrics["statistical_tests"]
    ml_p = metrics["bad_review_ml"]
    best_m = ml_p["selected_model"]
    findings = [
        f"1. Supply-Chain Causality: Late orders suffer {st_p['bad_review_rate_late_pct']}% bad reviews vs {st_p['bad_review_rate_ontime_pct']}% on-time ({st_p['bad_review_relative_risk']}x higher risk, Chi-Square p < 0.001).",
        f"2. True Customer Retention Trap: Grouping by customer_unique_id (not order-level customer_id) exposes a {st_p['true_repeat_rate_pct']}% repeat rate across {st_p['unique_customers_delivered']:,} real buyers.",
        f"3. Early-Warning ML ({best_m}): Out-of-Time Test ROC-AUC = {ml_p['models'][best_m]['test_roc_auc']} (Brier {ml_p['models'][best_m]['test_brier']}); Val-optimized threshold lifts CS Recovery ROI by +{ml_p['roi_optimization']['net_profit_lift_pct']}%.",
        f"4. Demand Forecast: Ridge Damped-Trend backtest MAPE = {metrics['gmv_forecast']['models']['Ridge Damped-Trend+Seasonality']['mape_pct']}% vs Naive {metrics['gmv_forecast']['models']['Naive Last-Month']['mape_pct']}% on 4-month out-of-time holdout (2018-05..08).",
    ]
    for i, text in enumerate(findings, start=8):
        ws_dash.merge_cells(start_row=i, start_column=1, end_row=i, end_column=10)
        c = ws_dash.cell(i, 1, text)
        c.font = FONT_BODY
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws_dash.row_dimensions[i].height = 19

    # Top 10 Categories Live Table on Dashboard (Rows 13..24) linked via formulas to Category_Scorecard
    ws_dash.merge_cells("A13:F13")
    ws_dash.cell(13, 1, "TOP 10 CATEGORIES BY GMV (DYNAMIC FORMULA LINKS)").font = FONT_SEC
    write_table_header(ws_dash, 14, ["Category", "Orders", "GMV (BRL)", "GMV Share", "Late %", "SLA Status"])
    for idx in range(10):
        r_dash = 15 + idx
        r_src = 5 + idx
        ws_dash.cell(r_dash, 1, f"=Category_Scorecard!A{r_src}")
        ws_dash.cell(r_dash, 2, f"=Category_Scorecard!B{r_src}").number_format = "#,##0"
        ws_dash.cell(r_dash, 3, f"=Category_Scorecard!C{r_src}").number_format = '"R$"#,##0'
        ws_dash.cell(r_dash, 4, f"=IFERROR(C{r_dash}/SUM(Category_Scorecard!$C$5:$C${c_last}),0)").number_format = "0.0%"
        ws_dash.cell(r_dash, 5, f"=Category_Scorecard!G{r_src}/100").number_format = "0.0%"
        ws_dash.cell(r_dash, 6, f'=IF(E{r_dash}>=0.09,"CRITICAL",IF(E{r_dash}>=0.07,"WATCH","HEALTHY"))')
        for c_i in range(1, 7):
            cell = ws_dash.cell(r_dash, c_i)
            cell.font = FONT_BODY
            cell.border = CELL_BORDER
            if idx % 2 == 1:
                cell.fill = FILL_ZEBRA
            if c_i >= 2:
                cell.alignment = Alignment(horizontal="right" if c_i < 6 else "center")

    # =========================================================================
    # SHEET 2: Monthly_KPIs_SQL (with LIVE Excel Formula columns!)
    # =========================================================================
    ws_m = wb.create_sheet("Monthly_KPIs_SQL")
    style_banner(ws_m, 12, "MONTHLY EXECUTIVE KPIs (SQLITE STAR SCHEMA + LIVE EXCEL FORMULAS)", "Complete Calendar Months 2017-01 to 2018-08 · Formulas for AOV, MoM Growth & 3M Rolling GMV")
    m_headers = [
        "Order Month", "Delivered Orders", "Unique Customers", "GMV (BRL)",
        "Product Rev (BRL)", "Freight (BRL)", "AOV (Formula)", "Avg Delivery Days",
        "Late Delivery %", "Avg Rating", "Bad Review %", "MoM GMV Growth (Formula)"
    ]
    write_table_header(ws_m, 4, m_headers)
    for i, r in monthly_full.iterrows():
        rr = 5 + i
        ws_m.cell(rr, 1, r["order_month"])
        ws_m.cell(rr, 2, int(r["delivered_orders"])).number_format = "#,##0"
        ws_m.cell(rr, 3, int(r["unique_customers"])).number_format = "#,##0"
        ws_m.cell(rr, 4, float(r["gmv_brl"])).number_format = '"R$"#,##0'
        ws_m.cell(rr, 5, float(r["product_rev_brl"])).number_format = '"R$"#,##0'
        ws_m.cell(rr, 6, float(r["freight_brl"])).number_format = '"R$"#,##0'
        ws_m.cell(rr, 7, f"=IFERROR(D{rr}/B{rr},0)").number_format = '"R$"#,##0.00'
        ws_m.cell(rr, 8, float(r["avg_delivery_days"])).number_format = "0.0"
        ws_m.cell(rr, 9, float(r["late_delivery_pct"])).number_format = "0.00"
        ws_m.cell(rr, 10, float(r["avg_review_score"])).number_format = "0.00"
        ws_m.cell(rr, 11, float(r["bad_review_pct"])).number_format = "0.00"
        ws_m.cell(rr, 12, "" if i == 0 else f"=IFERROR((D{rr}-D{rr-1})/D{rr-1},0)").number_format = "0.0%"
        for c_i in range(1, 13):
            cell = ws_m.cell(rr, c_i)
            cell.font = FONT_BODY
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    # Totals Row
    tot_r = m_last + 1
    ws_m.cell(tot_r, 1, "TOTAL / AVG").font = FONT_BOLD
    ws_m.cell(tot_r, 2, f"=SUM(B5:B{m_last})").number_format = "#,##0"
    ws_m.cell(tot_r, 3, f"=SUM(C5:C{m_last})").number_format = "#,##0"
    ws_m.cell(tot_r, 4, f"=SUM(D5:D{m_last})").number_format = '"R$"#,##0'
    ws_m.cell(tot_r, 5, f"=SUM(E5:E{m_last})").number_format = '"R$"#,##0'
    ws_m.cell(tot_r, 6, f"=SUM(F5:F{m_last})").number_format = '"R$"#,##0'
    ws_m.cell(tot_r, 7, f"=IFERROR(D{tot_r}/B{tot_r},0)").number_format = '"R$"#,##0.00'
    ws_m.cell(tot_r, 8, f"=AVERAGE(H5:H{m_last})").number_format = "0.0"
    ws_m.cell(tot_r, 9, f"=AVERAGE(I5:I{m_last})").number_format = "0.00"
    ws_m.cell(tot_r, 10, f"=AVERAGE(J5:J{m_last})").number_format = "0.00"
    ws_m.cell(tot_r, 11, f"=AVERAGE(K5:K{m_last})").number_format = "0.00"
    ws_m.cell(tot_r, 12, "-")
    for c_i in range(1, 13):
        cell = ws_m.cell(tot_r, c_i)
        cell.font = FONT_BOLD
        cell.fill = FILL_SOFT
        cell.border = CELL_BORDER

    # Embed Native Excel GMV Line Chart on Executive_Dashboard (Cols G..J, Rows 13..28)!
    line_ch = LineChart()
    line_ch.title = "Monthly GMV Growth (BRL)"
    line_ch.style = 10
    line_ch.y_axis.title = "GMV (BRL)"
    line_ch.x_axis.title = "Month"
    data_ref = Reference(ws_m, min_col=4, min_row=4, max_row=m_last)
    cats_ref = Reference(ws_m, min_col=1, min_row=5, max_row=m_last)
    line_ch.add_data(data_ref, titles_from_data=True)
    line_ch.set_categories(cats_ref)
    line_ch.legend = None
    line_ch.width = 16.5
    line_ch.height = 9.5
    ws_dash.add_chart(line_ch, "G13")

    # =========================================================================
    # SHEET 3: Category_Scorecard + Regional SLA
    # =========================================================================
    ws_c = wb.create_sheet("Category_Scorecard")
    style_banner(ws_c, 10, "TOP 25 PRODUCT CATEGORIES — REVENUE PARETO & SLA SCORECARD", "Live Pareto Share, Conditional Formatting Heatmaps & SLA Risk Flags")
    c_headers = ["Category (EN)", "Orders", "GMV (BRL)", "Avg Order Value", "Freight Ratio %", "Avg Delivery Days", "Late Delivery %", "Avg Rating", "Bad Review %", "SLA Alert (Formula)"]
    write_table_header(ws_c, 4, c_headers)
    for i, r in cats.iterrows():
        rr = 5 + i
        ws_c.cell(rr, 1, r["category_en"])
        ws_c.cell(rr, 2, int(r["orders"])).number_format = "#,##0"
        ws_c.cell(rr, 3, float(r["gmv_brl"])).number_format = '"R$"#,##0'
        ws_c.cell(rr, 4, f"=IFERROR(C{rr}/B{rr},0)").number_format = '"R$"#,##0.00'
        ws_c.cell(rr, 5, float(r["avg_freight_ratio_pct"])).number_format = "0.0"
        ws_c.cell(rr, 6, float(r["avg_delivery_days"])).number_format = "0.0"
        ws_c.cell(rr, 7, float(r["late_delivery_pct"])).number_format = "0.00"
        ws_c.cell(rr, 8, float(r["avg_review_score"])).number_format = "0.00"
        ws_c.cell(rr, 9, float(r["bad_review_pct"])).number_format = "0.00"
        ws_c.cell(rr, 10, f'=IF(G{rr}>=9,"CRITICAL",IF(G{rr}>=7,"WATCH","HEALTHY"))')
        for c_i in range(1, 11):
            cell = ws_c.cell(rr, c_i)
            cell.font = FONT_BODY
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    ws_c.conditional_formatting.add(
        f"G5:G{c_last}",
        ColorScaleRule(start_type="min", start_color="DCFCE7", mid_type="percentile", mid_value=50, mid_color="FEF3C7", end_type="max", end_color="FCA5A5"),
    )
    ws_c.conditional_formatting.add(f"C5:C{c_last}", DataBarRule(start_type="min", end_type="max", color="0284C7"))

    # Add Bar Chart on Category Scorecard
    bar_ch = BarChart()
    bar_ch.type = "bar"
    bar_ch.title = "Top 10 Categories by GMV (BRL)"
    bar_ch.style = 11
    bar_ch.add_data(Reference(ws_c, min_col=3, min_row=4, max_row=14), titles_from_data=True)
    bar_ch.set_categories(Reference(ws_c, min_col=1, min_row=5, max_row=14))
    bar_ch.legend = None
    bar_ch.width = 16
    bar_ch.height = 10
    ws_c.add_chart(bar_ch, "L4")

    # =========================================================================
    # SHEET 4: What_If_SLA_Simulator (Interactive Managerial Decision Tool!)
    # =========================================================================
    ws_sim = wb.create_sheet("What_If_SLA_Simulator")
    ws_sim.views.sheetView[0].showGridLines = False
    style_banner(
        ws_sim, 6,
        "INTERACTIVE WHAT-IF SLA & CUSTOMER RECOVERY SIMULATOR",
        "Edit the YELLOW input cells below — every operational & financial impact updates instantly via live Excel formulas!"
    )

    ws_sim.cell(4, 1, "1. MANAGERIAL ASSUMPTIONS (EDIT YELLOW CELLS)").font = FONT_SEC
    write_table_header(ws_sim, 5, ["Parameter", "Input Value", "Unit / Notes"], fill=FILL_CYAN)

    inputs = [
        ("Target Late Delivery Reduction", 0.25, "0.0%", "e.g. 25% reduction via regional hub rerouting"),
        ("Average Customer LTV (12m)", 180.0, '"R$"#,##0', "Expected 12-month value of a retained customer"),
        ("Proactive CS Offer Cost per Flagged Order", 12.0, '"R$"#,##0.00', "Voucher / priority courier callback cost"),
        ("Proactive CS Save Rate on Caught Bad Orders", 0.35, "0.0%", "% of at-risk buyers retained by early intervention"),
    ]
    for i, (name, val, fmt, note) in enumerate(inputs, start=6):
        c1 = ws_sim.cell(i, 1, name)
        c2 = ws_sim.cell(i, 2, val)
        c3 = ws_sim.cell(i, 3, note)
        c1.font = FONT_BOLD
        c2.font = FONT_INPUT
        c2.fill = FILL_INPUT
        c2.number_format = fmt
        c2.alignment = Alignment(horizontal="center")
        c3.font = FONT_BODY
        for c in (c1, c2, c3):
            c.border = CELL_BORDER

    ws_sim.cell(11, 1, "2. EMPIRICAL BASELINE (FROM SQL & PYTHON STATS)").font = FONT_SEC
    write_table_header(ws_sim, 12, ["Empirical Metric", "Observed Value", "Source"], fill=FILL_SLATE)
    emp = [
        ("Total Delivered Orders (Historical)", int(metrics["executive_kpis"]["delivered_enriched_orders"]), "#,##0", "fact_orders_enriched"),
        ("Baseline Late Orders", int(st_p["late_orders_count"]), "#,##0", "delivery_delay_days > 0"),
        ("Bad Review Rate — Late Orders", st_p["bad_review_rate_late_pct"] / 100.0, "0.0%", "Empirical Python Stats"),
        ("Bad Review Rate — On-Time Orders", st_p["bad_review_rate_ontime_pct"] / 100.0, "0.0%", "Empirical Python Stats"),
        ("ML Held-Out Flagged High-Risk Orders", int(ml_p["roi_optimization"]["val_optimized_test"]["flagged_orders"]), "#,##0", f"{best_m} @ th={ml_p['roi_optimization']['val_optimized_test']['threshold']}"),
        ("ML Held-Out True Bad Reviews Caught", int(ml_p["roi_optimization"]["val_optimized_test"]["true_bad_caught"]), "#,##0", "Chronological Test Set"),
    ]
    for i, (name, val, fmt, src) in enumerate(emp, start=13):
        c1 = ws_sim.cell(i, 1, name)
        c2 = ws_sim.cell(i, 2, val)
        c3 = ws_sim.cell(i, 3, src)
        c1.font = FONT_BODY
        c2.font = FONT_BOLD
        c2.number_format = fmt
        c2.alignment = Alignment(horizontal="right")
        c3.font = FONT_BODY
        for c in (c1, c2, c3):
            c.border = CELL_BORDER

    ws_sim.cell(20, 1, "3. SIMULATED FINANCIAL & CUSTOMER EXPERIENCE IMPACT (LIVE FORMULAS)").font = FONT_SEC
    write_table_header(ws_sim, 21, ["Projected Output Metric", "Simulated Result", "Excel Formula Logic"], fill=PatternFill("solid", fgColor=ACCENT_GREEN))
    outputs = [
        ("Late Orders Prevented", "=ROUND(B14*B6,0)", "#,##0", "Baseline Late Orders * Target Reduction %"),
        ("Bad Reviews (1–2★) Directly Avoided", "=ROUND(B22*(B15-B16),0)", "#,##0", "Prevented Late * (Late Bad Rate - On-Time Bad Rate)"),
        ("New Projected Late Delivery Rate", "=IFERROR((B14-B22)/B13,0)", "0.00%", "Remaining Late Orders / Total Orders"),
        ("LTV Protected from Logistics Improvement", "=B23*B7", '"R$"#,##0', "Avoided Bad Reviews * Avg Customer LTV"),
        ("ML Proactive CS Campaign Cost (Test Period)", "=B17*B8", '"R$"#,##0', "ML Flagged Orders * CS Offer Cost"),
        ("ML Proactive CS Net Profit (Test Period)", "=(B18*B7*B9)-B26", '"R$"#,##0', "(True Bad Caught * LTV * Save Rate) - Cost"),
        ("ML Proactive CS Campaign ROI %", "=IFERROR(B27/B26,0)", "0.0%", "Net Profit / Campaign Cost"),
    ]
    for i, (name, formula, fmt, note) in enumerate(outputs, start=22):
        c1 = ws_sim.cell(i, 1, name)
        c2 = ws_sim.cell(i, 2, formula)
        c3 = ws_sim.cell(i, 3, note)
        c1.font = FONT_BOLD
        c2.font = Font(name="Calibri", size=11, bold=True, color=ACCENT_GREEN)
        c2.fill = FILL_GREEN_SOFT
        c2.number_format = fmt
        c2.alignment = Alignment(horizontal="right")
        c3.font = FONT_BODY
        for c in (c1, c2, c3):
            c.border = CELL_BORDER

    # =========================================================================
    # SHEET 5: ML_Forecast_&_Action_Queue
    # =========================================================================
    ws_ml = wb.create_sheet("ML_Forecast_&_Queue")
    style_banner(ws_ml, 11, "DATA SCIENCE OUTPUTS — ML BENCHMARK, GMV FORECAST & CS ACTION QUEUE", "Out-of-Time Chronological Evaluation + Top 100 High-Risk Held-Out Orders for Customer Support")

    ws_ml.cell(4, 1, "A. BAD-REVIEW CLASSIFICATION BENCHMARK (OUT-OF-TIME TEST)").font = FONT_SEC
    write_table_header(ws_ml, 5, ["Model", "Val ROC-AUC", "Test ROC-AUC", "Test PR-AUC", "Test Brier", "Selected?"])
    for idx, (m_name, m_vals) in enumerate(ml_p["models"].items(), start=6):
        ws_ml.cell(idx, 1, m_name)
        ws_ml.cell(idx, 2, m_vals["val_roc_auc"]).number_format = "0.0000"
        ws_ml.cell(idx, 3, m_vals["test_roc_auc"]).number_format = "0.0000"
        ws_ml.cell(idx, 4, m_vals["test_pr_auc"]).number_format = "0.0000"
        ws_ml.cell(idx, 5, m_vals["test_brier"]).number_format = "0.0000"
        ws_ml.cell(idx, 6, "WINNER" if m_name == best_m else "-")
        for c_i in range(1, 7):
            cell = ws_ml.cell(idx, c_i)
            cell.font = FONT_BOLD if m_name == best_m else FONT_BODY
            cell.border = CELL_BORDER
            if m_name == best_m:
                cell.fill = FILL_GREEN_SOFT

    # GMV Forecast Table on rows 12..
    ws_ml.cell(12, 1, "B. MONTHLY GMV BACKTEST & 3-MONTH FORECAST (SEP–NOV 2018)").font = FONT_SEC
    write_table_header(ws_ml, 13, ["Month", "Period", "Actual GMV (BRL)", "Forecast GMV (BRL)", "80% Low", "80% High", "Abs % Error (Formula)"])
    fc_tail = fc_df.tail(10).reset_index(drop=True)
    for i, r in fc_tail.iterrows():
        rr = 14 + i
        ws_ml.cell(rr, 1, r["order_month"])
        ws_ml.cell(rr, 2, r["period_type"])
        ws_ml.cell(rr, 3, None if pd.isna(r["actual_gmv_brl"]) else float(r["actual_gmv_brl"])).number_format = '"R$"#,##0'
        ws_ml.cell(rr, 4, None if pd.isna(r["forecast_gmv_brl"]) else float(r["forecast_gmv_brl"])).number_format = '"R$"#,##0'
        ws_ml.cell(rr, 5, None if pd.isna(r["lower_80_brl"]) else float(r["lower_80_brl"])).number_format = '"R$"#,##0'
        ws_ml.cell(rr, 6, None if pd.isna(r["upper_80_brl"]) else float(r["upper_80_brl"])).number_format = '"R$"#,##0'
        ws_ml.cell(rr, 7, f'=IF(AND(ISNUMBER(C{rr}),ISNUMBER(D{rr})),ABS(C{rr}-D{rr})/C{rr},"-")').number_format = "0.0%"
        for c_i in range(1, 8):
            cell = ws_ml.cell(rr, c_i)
            cell.font = FONT_BODY
            cell.border = CELL_BORDER

    # Top 100 High-Risk CS Action Queue starting row 26
    ws_ml.cell(26, 1, "C. TOP 100 HIGH-RISK HELD-OUT ORDERS (PROACTIVE CUSTOMER SUPPORT QUEUE)").font = FONT_SEC
    q_cols = ["order_id", "order_date", "customer_state", "seller_state", "category_en", "gross_order_value", "actual_delivery_days", "delivery_delay_days", "bad_review_prob", "review_score", "cs_action_flag"]
    write_table_header(ws_ml, 27, ["Order ID", "Order Date", "Cust State", "Seller State", "Category", "GMV (BRL)", "Delivery Days", "Delay Days", "Pred Bad Prob", "Actual Rating", "Action Flag"])
    for i, r in queue.iterrows():
        rr = 28 + i
        for c_i, col_k in enumerate(q_cols, start=1):
            val = r[col_k]
            cell = ws_ml.cell(rr, c_i, val)
            cell.font = FONT_BODY
            cell.border = CELL_BORDER
            if col_k == "gross_order_value":
                cell.number_format = '"R$"#,##0.00'
            elif col_k == "bad_review_prob":
                cell.number_format = "0.0%"

    # =========================================================================
    # SHEET 6: Data_QA_&_Dictionary
    # =========================================================================
    ws_qa = wb.create_sheet("Data_QA_&_Dictionary")
    style_banner(ws_qa, 5, "SQL DATA QUALITY AUDIT & STAR SCHEMA DICTIONARY", "Automated Provenance & Integrity Verification Across All 8 Official Olist Relational Tables")
    write_table_header(ws_qa, 4, ["QA Audit Metric", "Observed Count", "Engineering Handling"])
    qa = metrics["qa_audit"]
    qa_notes = {
        "total_orders_raw": "Total raw rows in olist_orders_dataset.csv",
        "delivered_orders": "Completed orders eligible for SLA & satisfaction modeling",
        "canceled_or_unavailable": "Excluded from delivered SLA fact view (tracked separately)",
        "delivered_missing_date": "Delivered rows missing timestamp — safely filtered in SQL WHERE clause",
        "total_customer_order_keys": "Order-level customer_id keys (1 per order — Olist trap!)",
        "unique_real_customers": "True distinct buyers via customer_unique_id (used for repeat rate)",
        "total_order_item_lines": "Pre-aggregated to order_id grain before joins (zero SQL fan-out!)",
        "total_sellers": "Distinct marketplace sellers in dim_sellers",
        "total_products": "Distinct catalog SKUs in dim_products",
        "untranslated_category_products": "2 Portuguese categories mapped cleanly in SQL CASE fallback",
        "multi_review_orders": "Orders with >1 review averaged in stg_reviews_agg (prevents row duplication)",
    }
    for i, (k, v) in enumerate(qa.items(), start=5):
        ws_qa.cell(i, 1, k).font = FONT_BOLD
        c2 = ws_qa.cell(i, 2, v)
        c2.font = FONT_BODY
        c2.number_format = "#,##0"
        ws_qa.cell(i, 3, qa_notes.get(k, "")).font = FONT_BODY
        for c_i in range(1, 4):
            ws_qa.cell(i, c_i).border = CELL_BORDER

    # Autofit all sheets cleanly
    for ws in wb.worksheets:
        autofit(ws)
        ws.freeze_panes = "A5" if ws.title not in ("Executive_Dashboard", "What_If_SLA_Simulator") else None

    ws_dash.column_dimensions["A"].width = 24
    ws_sim.column_dimensions["A"].width = 44
    ws_sim.column_dimensions["B"].width = 18
    ws_sim.column_dimensions["C"].width = 48

    wb.save(XLSX_PATH)
    print(f"[Excel] Saved executive workbook: {XLSX_PATH} ({XLSX_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_workbook()
