"""Automated end-to-end QA tests for Olist Full-Stack Analytics (SQL + Python + ML + Excel)."""

import json
import sqlite3
from pathlib import Path

import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
DB_PATH = OUT_DIR / "olist_dw.db"
METRICS_PATH = OUT_DIR / "metrics.json"
XLSX_PATH = OUT_DIR / "Olist_Executive_Analytics_Workbook.xlsx"


def test_sql_zero_fanout() -> None:
    assert DB_PATH.exists(), "SQLite data warehouse missing!"
    conn = sqlite3.connect(DB_PATH)
    tot, uniq = conn.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM fact_orders_enriched").fetchone()
    conn.close()
    assert tot > 90000, f"Expected >90k delivered orders, got {tot}"
    assert tot == uniq, f"SQL FAN-OUT DETECTED! rows={tot} != distinct order_id={uniq}"


def test_metrics_and_ml_integrity() -> None:
    m = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    st = m["statistical_tests"]
    assert st["chi2_p_value"] < 0.001, "Expected highly significant SLA delay -> bad review relationship"
    assert st["bad_review_relative_risk"] > 3.0, "Late deliveries should carry >3x bad review risk"
    assert 1.0 <= st["true_repeat_rate_pct"] <= 10.0, "Repeat rate sanity check failed"

    ml = m["bad_review_ml"]
    best = ml["selected_model"]
    assert ml["models"][best]["val_roc_auc"] > 0.72, "Validation ROC-AUC too low"
    assert ml["models"][best]["test_roc_auc"] > 0.68, "Out-of-Time Test ROC-AUC too low"
    assert ml["models"][best]["test_pr_auc"] > 0.28, "Out-of-Time Test PR-AUC too low"
    assert ml["models"][best]["test_brier"] < 0.085, "Model calibration Brier score too high"
    assert ml["roi_optimization"]["val_optimized_test"]["net_profit_brl"] > ml["roi_optimization"]["default_050_test"]["net_profit_brl"], (
        "Val-optimized CS threshold should beat default 0.50 on held-out test profit"
    )
    assert len(ml["top_shap_features"]) == 12

    ts = m["gmv_forecast"]["models"]["Ridge Damped-Trend+Seasonality"]
    assert ts["mape_pct"] < 15.0, f"Forecast MAPE unexpectedly high: {ts['mape_pct']}%"


def test_excel_workbook_formulas_and_charts() -> None:
    assert XLSX_PATH.exists(), "Executive Excel workbook missing!"
    wb = openpyxl.load_workbook(XLSX_PATH, data_only=False)
    expected_sheets = {
        "Executive_Dashboard",
        "Monthly_KPIs_SQL",
        "Category_Scorecard",
        "What_If_SLA_Simulator",
        "ML_Forecast_&_Queue",
        "Data_QA_&_Dictionary",
    }
    assert expected_sheets.issubset(set(wb.sheetnames)), f"Missing sheets: {expected_sheets - set(wb.sheetnames)}"

    # Verify live dynamic Excel formulas exist on Dashboard & Simulator
    dash_formula_count = sum(
        1 for row in wb["Executive_Dashboard"].iter_rows(values_only=True)
        for v in row if isinstance(v, str) and v.startswith("=")
    )
    sim_formula_count = sum(
        1 for row in wb["What_If_SLA_Simulator"].iter_rows(values_only=True)
        for v in row if isinstance(v, str) and v.startswith("=")
    )
    assert dash_formula_count >= 50, f"Expected >=50 live formulas on Executive_Dashboard, got {dash_formula_count}"
    assert sim_formula_count >= 7, f"Expected >=7 live formulas on What_If_SLA_Simulator, got {sim_formula_count}"
    assert len(wb["Executive_Dashboard"]._charts) >= 1, "Missing native Excel chart on Executive_Dashboard"
    assert len(wb["Category_Scorecard"]._charts) >= 1, "Missing native Excel chart on Category_Scorecard"


def test_visual_and_csv_artifacts() -> None:
    figs = [
        "01_supply_chain_sla_impact.png",
        "02_bad_review_ml_benchmark.png",
        "03_bad_review_shap_drivers.png",
        "04_gmv_timeseries_forecast.png",
    ]
    for f in figs:
        p = OUT_DIR / "figures" / f
        assert p.exists() and p.stat().st_size > 25000, f"Invalid chart: {p}"

    q = pd.read_csv(OUT_DIR / "cs_high_risk_action_queue.csv")
    assert len(q) == 500
    assert (q["bad_review_prob"].between(0, 1)).all()


if __name__ == "__main__":
    test_sql_zero_fanout()
    test_metrics_and_ml_integrity()
    test_excel_workbook_formulas_and_charts()
    test_visual_and_csv_artifacts()
    print("ALL OLIST FULL-STACK ANALYTICS (SQL + PYTHON + ML + EXCEL) TESTS PASSED!")
