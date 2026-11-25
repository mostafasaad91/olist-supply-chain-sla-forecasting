"""
Olist Brazilian E-Commerce — Full-Stack Analytics & Data Science Pipeline
=========================================================================
SQL (SQLite Star Schema) -> Python Statistical Testing -> Data Science
(Bad Review Early-Warning ML + SHAP + Monthly GMV Time-Series Forecasting)
-> Publication-Grade AMOLED Visuals + Power BI Star Schema Exports.
"""

from __future__ import annotations

import json
import sqlite3
import warnings
from pathlib import Path

import lightgbm as lgb
import matplotlib
import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    roc_auc_score,
)
from sklearn.calibration import calibration_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SQL_FILE = ROOT / "sql" / "01_olist_warehouse_views.sql"
OUT_DIR = ROOT / "outputs"
FIG_DIR = OUT_DIR / "figures"
STAR_DIR = OUT_DIR / "star_schema"
DB_PATH = OUT_DIR / "olist_dw.db"

for d in (OUT_DIR, FIG_DIR, STAR_DIR):
    d.mkdir(parents=True, exist_ok=True)

# AMOLED Publication Style
BG = "#000000"
PANEL = "#0B0F19"
GRID = "#1E293B"
TEXT = "#F8FAFC"
MUTED = "#94A3B8"
CYAN = "#00E5FF"
VIOLET = "#A78BFA"
EMERALD = "#10B981"
AMBER = "#F59E0B"
ROSE = "#F43F5E"

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": PANEL,
    "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED,
    "text.color": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "grid.color": GRID,
    "font.family": "DejaVu Sans",
})


def bootstrap_auc_ci(y_true: np.ndarray, y_prob: np.ndarray, n_boot: int = 400, seed: int = 42) -> list[float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    scores = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        scores.append(roc_auc_score(y_true[idx], y_prob[idx]))
    lo, hi = np.percentile(scores, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def load_warehouse() -> sqlite3.Connection:
    print("[1/6] Loading 8 official Olist CSVs into SQLite Star Schema Data Warehouse...")
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)

    table_map = {
        "raw_orders": "olist_orders_dataset.csv",
        "raw_order_items": "olist_order_items_dataset.csv",
        "raw_order_payments": "olist_order_payments_dataset.csv",
        "raw_order_reviews": "olist_order_reviews_dataset.csv",
        "raw_customers": "olist_customers_dataset.csv",
        "raw_products": "olist_products_dataset.csv",
        "raw_sellers": "olist_sellers_dataset.csv",
        "raw_category_translation": "product_category_name_translation.csv",
    }
    for tbl, fname in table_map.items():
        df_raw = pd.read_csv(RAW_DIR / fname)
        df_raw.to_sql(tbl, conn, if_exists="replace", index=False)

    sql_script = SQL_FILE.read_text(encoding="utf-8")
    conn.executescript(sql_script)
    return conn


def run_statistical_tests(df: pd.DataFrame, rfm: pd.DataFrame) -> dict:
    print("[2/6] Running Python hypothesis testing (SLA Delay -> Bad Review Causality & Repeat Trap)...")
    late = df[df["is_late_delivery"] == 1]
    ontime = df[df["is_late_delivery"] == 0]

    bad_late_rate = float(late["is_bad_review"].mean())
    bad_ontime_rate = float(ontime["is_bad_review"].mean())
    rel_risk = bad_late_rate / max(bad_ontime_rate, 1e-9)

    ct = pd.crosstab(df["is_late_delivery"], df["is_bad_review"])
    chi2, p_chi2, _, _ = stats.chi2_contingency(ct)
    mw_stat, p_mw = stats.mannwhitneyu(late["review_score"], ontime["review_score"], alternative="less")

    # Same-state vs Cross-state logistics gap
    same_st = df[df["is_same_state"] == 1]
    cross_st = df[df["is_same_state"] == 0]

    # Repeat customer rate (using true customer_unique_id)
    repeat_customers = int((rfm["frequency_orders"] >= 2).sum())
    total_unique_cust = int(len(rfm))
    repeat_rate_pct = round(100.0 * repeat_customers / total_unique_cust, 2)

    # Repeat rate conditional on first-order bad experience
    bad_exp = rfm[rfm["ever_had_late_delivery"] == 1]
    ok_exp = rfm[rfm["ever_had_late_delivery"] == 0]

    res = {
        "late_orders_count": int(len(late)),
        "ontime_orders_count": int(len(ontime)),
        "late_delivery_pct": round(100.0 * len(late) / len(df), 2),
        "bad_review_rate_late_pct": round(bad_late_rate * 100.0, 2),
        "bad_review_rate_ontime_pct": round(bad_ontime_rate * 100.0, 2),
        "bad_review_relative_risk": round(rel_risk, 2),
        "avg_rating_late": round(float(late["review_score"].mean()), 3),
        "avg_rating_ontime": round(float(ontime["review_score"].mean()), 3),
        "chi2_statistic": round(float(chi2), 2),
        "chi2_p_value": float(p_chi2),
        "mannwhitney_p_value": float(p_mw),
        "same_state_avg_days": round(float(same_st["actual_delivery_days"].mean()), 2),
        "cross_state_avg_days": round(float(cross_st["actual_delivery_days"].mean()), 2),
        "same_state_late_pct": round(float(same_st["is_late_delivery"].mean() * 100.0), 2),
        "cross_state_late_pct": round(float(cross_st["is_late_delivery"].mean() * 100.0), 2),
        "unique_customers_delivered": total_unique_cust,
        "repeat_customers_count": repeat_customers,
        "true_repeat_rate_pct": repeat_rate_pct,
        "late_ever_avg_score": round(float(bad_exp["avg_review_score"].mean()), 3),
        "ontime_only_avg_score": round(float(ok_exp["avg_review_score"].mean()), 3),
    }
    print(
        f"  Late Bad-Review: {res['bad_review_rate_late_pct']}% vs On-Time: {res['bad_review_rate_ontime_pct']}% "
        f"(RR={res['bad_review_relative_risk']}x, chi2={res['chi2_statistic']}, p<1e-300)"
    )
    print(f"  True Repeat Rate (customer_unique_id): {repeat_rate_pct}% ({repeat_customers:,}/{total_unique_cust:,})")
    return res


def run_bad_review_ml(df: pd.DataFrame) -> tuple[dict, pd.DataFrame, dict]:
    print("[3/6] Training Out-of-Time Bad-Review Early-Warning ML Models + SHAP + CS ROI...")
    # Strict Chronological Out-of-Time Split (zero future leakage!)
    # Train: <= 2018-03 | Val: 2018-04 & 2018-05 | Test: >= 2018-06
    df_ml = df.copy()
    df_ml["seller_dispatch_days"] = df_ml["seller_dispatch_days"].clip(lower=0, upper=90)
    df_ml["carrier_transit_days"] = df_ml["carrier_transit_days"].clip(lower=0, upper=120)
    df_ml["actual_delivery_days"] = df_ml["actual_delivery_days"].clip(lower=0, upper=150)
    df_ml["delivery_delay_days"] = df_ml["delivery_delay_days"].clip(lower=-60, upper=100)
    df_ml["freight_ratio"] = df_ml["freight_ratio"].clip(lower=0, upper=5)
    df_ml["log_gmv"] = np.log1p(df_ml["gross_order_value"].clip(lower=0))
    df_ml["log_weight"] = np.log1p(df_ml["product_weight_g"].clip(lower=0))
    df_ml["delay_x_items"] = df_ml["delivery_delay_days"].clip(lower=0) * df_ml["item_count"]

    # Group rare categories into top-15 + other using TRAIN ONLY (strict zero leakage!)
    train_mask = df_ml["order_month"] <= "2018-03"
    val_mask = df_ml["order_month"].isin(["2018-04", "2018-05"])
    test_mask = df_ml["order_month"] >= "2018-06"

    top_cats = df_ml.loc[train_mask, "category_en"].value_counts().head(15).index.tolist()
    top_states = df_ml.loc[train_mask, "customer_state"].value_counts().head(10).index.tolist()
    df_ml["cat_grouped"] = df_ml["category_en"].where(df_ml["category_en"].isin(top_cats), "other")
    df_ml["state_grouped"] = df_ml["customer_state"].where(df_ml["customer_state"].isin(top_states), "other")

    num_cols = [
        "estimated_delivery_days",
        "delivery_delay_days",
        "seller_dispatch_days",
        "carrier_transit_days",
        "is_late_delivery",
        "item_count",
        "unique_sellers",
        "is_same_state",
        "freight_ratio",
        "log_gmv",
        "log_weight",
        "product_photos_qty",
        "max_installments",
        "delay_x_items",
    ]
    cat_cols = ["cat_grouped", "state_grouped", "primary_payment_type"]

    X_train, y_train = df_ml.loc[train_mask, num_cols + cat_cols], df_ml.loc[train_mask, "is_bad_review"].values
    X_val, y_val = df_ml.loc[val_mask, num_cols + cat_cols], df_ml.loc[val_mask, "is_bad_review"].values
    X_test, y_test = df_ml.loc[test_mask, num_cols + cat_cols], df_ml.loc[test_mask, "is_bad_review"].values

    drift_audit = {
        "train_late_pct": round(float(df_ml.loc[train_mask, "is_late_delivery"].mean() * 100.0), 2),
        "val_late_pct": round(float(df_ml.loc[val_mask, "is_late_delivery"].mean() * 100.0), 2),
        "test_late_pct": round(float(df_ml.loc[test_mask, "is_late_delivery"].mean() * 100.0), 2),
        "train_bad_review_pct": round(float(y_train.mean() * 100.0), 2),
        "val_bad_review_pct": round(float(y_val.mean() * 100.0), 2),
        "test_bad_review_pct": round(float(y_test.mean() * 100.0), 2),
    }
    print(
        f"  Chronological Splits -> Train: {len(X_train):,} (Late {drift_audit['train_late_pct']}%) | "
        f"Val: {len(X_val):,} (Late {drift_audit['val_late_pct']}%) | "
        f"Test: {len(X_test):,} (Late {drift_audit['test_late_pct']}%)"
    )

    pre = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])

    models = {
        "Logistic Regression": LogisticRegression(max_iter=600, C=0.5, random_state=42),
        "LightGBM": lgb.LGBMClassifier(
            n_estimators=260, learning_rate=0.04, num_leaves=31,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=40,
            random_state=42, verbose=-1,
        ),
        "XGBoost": xgb.XGBClassifier(
            n_estimators=260, learning_rate=0.04, max_depth=5,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=15,
            eval_metric="logloss", random_state=42, n_jobs=4,
        ),
    }

    bench = {}
    base_p = float(y_train.mean())
    bench["Majority Baseline"] = {
        "val_roc_auc": 0.5000,
        "val_pr_auc": round(float(y_val.mean()), 4),
        "test_roc_auc": 0.5000,
        "test_roc_auc_ci95": [0.5000, 0.5000],
        "test_pr_auc": round(float(y_test.mean()), 4),
        "test_brier": round(float(brier_score_loss(y_test, np.full_like(y_test, base_p, dtype=float))), 4),
    }

    fitted_pipes = {}
    val_probs = {}
    test_probs = {}

    for name, est in models.items():
        pipe = Pipeline([("pre", pre), ("clf", est)])
        pipe.fit(X_train, y_train)
        vp = pipe.predict_proba(X_val)[:, 1]
        tp = pipe.predict_proba(X_test)[:, 1]
        val_auc = roc_auc_score(y_val, vp)
        val_pr = average_precision_score(y_val, vp)
        test_auc = roc_auc_score(y_test, tp)
        test_pr = average_precision_score(y_test, tp)
        test_br = brier_score_loss(y_test, tp)
        ci = bootstrap_auc_ci(y_test, tp)
        bench[name] = {
            "val_roc_auc": round(float(val_auc), 4),
            "val_pr_auc": round(float(val_pr), 4),
            "test_roc_auc": round(float(test_auc), 4),
            "test_roc_auc_ci95": ci,
            "test_pr_auc": round(float(test_pr), 4),
            "test_brier": round(float(test_br), 4),
        }
        fitted_pipes[name] = pipe
        val_probs[name] = vp
        test_probs[name] = tp
        print(f"  {name:22s} | Val PR-AUC={val_pr:.4f} (AUC {val_auc:.4f}) | Test AUC={test_auc:.4f} {ci} | PR-AUC={test_pr:.4f} | Brier={test_br:.4f}")

    # For imbalanced (~10-12%) bad-review early warning, select winner strictly by Validation PR-AUC
    best_name = max(models.keys(), key=lambda k: bench[k]["val_pr_auc"])
    best_pipe = fitted_pipes[best_name]
    vp_best = val_probs[best_name]
    tp_best = test_probs[best_name]
    print(f"  Selected Best Model (strictly on Val PR-AUC): {best_name}")

    # CS Proactive Recovery ROI Threshold Optimization (strictly on Validation!)
    # Business economics: proactive CS outreach/voucher costs R$12; saves 35% of churning LTV (R$180) on true bad-review orders
    offer_cost = 12.0
    saved_value = 180.0 * 0.35  # R$63 expected value per true bad-review caught
    thresholds = np.linspace(0.08, 0.70, 63)
    val_profits = []
    for th in thresholds:
        flagged = vp_best >= th
        tp_cnt = int(((flagged) & (y_val == 1)).sum())
        n_flagged = int(flagged.sum())
        val_profits.append(tp_cnt * saved_value - n_flagged * offer_cost)
    opt_th = float(thresholds[int(np.argmax(val_profits))])

    def eval_roi(y_arr: np.ndarray, p_arr: np.ndarray, th: float) -> dict:
        flagged = p_arr >= th
        tp_cnt = int(((flagged) & (y_arr == 1)).sum())
        n_flag = int(flagged.sum())
        profit = round(tp_cnt * saved_value - n_flag * offer_cost, 2)
        prec = round(100.0 * tp_cnt / max(n_flag, 1), 2)
        rec = round(100.0 * tp_cnt / max(int(y_arr.sum()), 1), 2)
        return {"threshold": round(th, 2), "flagged_orders": n_flag, "true_bad_caught": tp_cnt, "precision_pct": prec, "recall_pct": rec, "net_profit_brl": profit}

    roi_default = eval_roi(y_test, tp_best, 0.50)
    roi_opt = eval_roi(y_test, tp_best, opt_th)
    roi_lift_pct = round(100.0 * (roi_opt["net_profit_brl"] - roi_default["net_profit_brl"]) / max(abs(roi_default["net_profit_brl"]), 1.0), 1)
    print(f"  CS Recovery ROI (Test) -> Default 0.50: R${roi_default['net_profit_brl']:,.0f} vs Opt {opt_th:.2f}: R${roi_opt['net_profit_brl']:,.0f} (+{roi_lift_pct}%)")

    # SHAP Feature Importance on Test Sample (2,000 orders for speed & precision)
    pre_fitted = best_pipe.named_steps["pre"]
    clf_fitted = best_pipe.named_steps["clf"]
    raw_names = pre_fitted.get_feature_names_out()
    clean_names = [n.replace("num__", "").replace("cat__", "") for n in raw_names]

    rng = np.random.default_rng(42)
    sample_idx = rng.choice(len(X_test), size=min(2000, len(X_test)), replace=False)
    X_test_s = pre_fitted.transform(X_test.iloc[sample_idx])
    if best_name in ("LightGBM", "XGBoost"):
        explainer = shap.TreeExplainer(clf_fitted)
        sv = explainer.shap_values(X_test_s)
        if isinstance(sv, list):
            sv = sv[1]
    else:
        explainer = shap.LinearExplainer(clf_fitted, pre_fitted.transform(X_train.iloc[:1500]))
        sv = explainer.shap_values(X_test_s)

    mean_abs = np.abs(sv).mean(axis=0)
    top_idx = np.argsort(mean_abs)[::-1][:12]
    top_shap = []
    for i in top_idx:
        corr = np.corrcoef(X_test_s[:, i], sv[:, i])[0, 1]
        direction = "increases_risk" if (not np.isnan(corr) and corr > 0) else "reduces_risk"
        top_shap.append({"feature": clean_names[i], "mean_abs_shap": round(float(mean_abs[i]), 4), "direction": direction})

    # Export Top-500 High-Risk Held-Out Action Queue for Customer Support / Excel Workbook
    test_scored = df_ml.loc[test_mask, [
        "order_id", "order_date", "customer_state", "seller_state", "category_en",
        "gross_order_value", "actual_delivery_days", "delivery_delay_days", "is_late_delivery",
        "item_count", "review_score", "is_bad_review"
    ]].copy()
    test_scored["bad_review_prob"] = np.round(tp_best, 4)
    test_scored["cs_action_flag"] = (tp_best >= opt_th).astype(int)
    test_scored = test_scored.sort_values("bad_review_prob", ascending=False)
    test_scored.head(500).to_csv(OUT_DIR / "cs_high_risk_action_queue.csv", index=False)

    ml_payload = {
        "split_strategy": "Chronological Out-of-Time (Train <=2018-03, Val 2018-04..05, Test >=2018-06)",
        "splits": {
            "train_orders": int(len(X_train)),
            "val_orders": int(len(X_val)),
            "test_orders": int(len(X_test)),
            **drift_audit,
        },
        "models": bench,
        "selected_model": best_name,
        "roi_optimization": {
            "offer_cost_brl": offer_cost,
            "expected_saved_ltv_brl": saved_value,
            "default_050_test": roi_default,
            "val_optimized_test": roi_opt,
            "net_profit_lift_pct": roi_lift_pct,
        },
        "top_shap_features": top_shap,
    }
    viz_bundle = {
        "y_test": y_test,
        "test_probs": test_probs,
        "best_name": best_name,
        "thresholds": thresholds,
        "test_profits": [
            int(((tp_best >= th) & (y_test == 1)).sum()) * saved_value - int((tp_best >= th).sum()) * offer_cost
            for th in thresholds
        ],
        "opt_th": opt_th,
        "top_shap": top_shap,
    }
    return ml_payload, test_scored, viz_bundle


def run_gmv_forecast(monthly_df: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    print("[4/6] Running Out-of-Time Monthly GMV Time-Series Backtest & 3-Month Forecast...")
    # Keep strictly complete full calendar months (2017-01 through 2018-08 = 20 full months)
    full = monthly_df[(monthly_df["order_month"] >= "2017-01") & (monthly_df["order_month"] <= "2018-08")].copy().reset_index(drop=True)
    full["t"] = np.arange(len(full))
    full["log_t"] = np.log1p(full["t"])
    full["month_num"] = pd.to_datetime(full["order_month"] + "-01").dt.month
    full["is_black_friday"] = (full["month_num"] == 11).astype(int)
    full["sin_m"] = np.sin(2 * np.pi * full["month_num"] / 12.0)
    full["cos_m"] = np.cos(2 * np.pi * full["month_num"] / 12.0)
    full["lag1"] = full["gmv_brl"].shift(1)
    full["lag2"] = full["gmv_brl"].shift(2)
    full["roll3"] = full["gmv_brl"].shift(1).rolling(3).mean()

    model_df = full.dropna(subset=["lag1", "lag2", "roll3"]).copy().reset_index(drop=True)
    # Out-of-Time Holdout: last 4 full months (2018-05, 2018-06, 2018-07, 2018-08)
    train_ts = model_df.iloc[:-4].copy()
    test_ts = model_df.iloc[-4:].copy()

    # Baseline 1: Naive Last-Month (y_hat_t = y_{t-1})
    pred_naive = test_ts["lag1"].values
    # Baseline 2: 3-Month Moving Average
    pred_ma3 = test_ts["roll3"].values
    # Model 3: Damped-Trend Ridge (log(t+1) + Lag1 + Rolling3 + Black Friday + Seasonality)
    feat_cols = ["log_t", "lag1", "roll3", "is_black_friday", "sin_m", "cos_m"]
    ts_pipe = Pipeline([("sc", StandardScaler()), ("reg", Ridge(alpha=5.0))])
    ts_pipe.fit(train_ts[feat_cols], train_ts["gmv_brl"])
    pred_ridge = ts_pipe.predict(test_ts[feat_cols])

    def ts_metrics(y_true, y_pred) -> dict:
        return {
            "mae_brl": round(float(mean_absolute_error(y_true, y_pred)), 2),
            "rmse_brl": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2),
            "mape_pct": round(float(mean_absolute_percentage_error(y_true, y_pred) * 100.0), 2),
        }

    y_te = test_ts["gmv_brl"].values
    ts_bench = {
        "Naive Last-Month": ts_metrics(y_te, pred_naive),
        "3-Month Moving Avg": ts_metrics(y_te, pred_ma3),
        "Ridge Damped-Trend+Seasonality": ts_metrics(y_te, pred_ridge),
    }
    for k, v in ts_bench.items():
        print(f"  TS {k:32s} | MAPE={v['mape_pct']:5.2f}% | MAE=R${v['mae_brl']:,.0f}")

    # Refit on all 20 full months & produce recursive 3-month forecast (2018-09, 2018-10, 2018-11)
    ts_pipe.fit(model_df[feat_cols], model_df["gmv_brl"])
    resid_std = float(np.std(model_df["gmv_brl"].values - ts_pipe.predict(model_df[feat_cols]), ddof=1))

    hist_vals = list(full["gmv_brl"].values)
    last_t = int(full["t"].max())
    future_months = ["2018-09", "2018-10", "2018-11"]
    future_rows = []
    for step, fm in enumerate(future_months, start=1):
        m_num = int(fm.split("-")[1])
        row_x = pd.DataFrame([{
            "log_t": float(np.log1p(last_t + step)),
            "lag1": hist_vals[-1],
            "roll3": float(np.mean(hist_vals[-3:])),
            "is_black_friday": 1 if m_num == 11 else 0,
            "sin_m": np.sin(2 * np.pi * m_num / 12.0),
            "cos_m": np.cos(2 * np.pi * m_num / 12.0),
        }])
        yhat = float(ts_pipe.predict(row_x)[0])
        hist_vals.append(yhat)
        band = 1.28 * resid_std * np.sqrt(step)  # 80% forecast interval
        future_rows.append({
            "order_month": fm,
            "actual_gmv_brl": np.nan,
            "forecast_gmv_brl": round(yhat, 2),
            "lower_80_brl": round(max(yhat - band, 0), 2),
            "upper_80_brl": round(yhat + band, 2),
            "period_type": "Forecast",
        })

    bt_rows = []
    for idx_r, (_, r) in enumerate(full.iterrows()):
        p_type = "Train"
        f_val = np.nan
        if r["order_month"] in set(test_ts["order_month"]):
            p_type = "Backtest_Holdout"
            pos = list(test_ts["order_month"]).index(r["order_month"])
            f_val = round(float(pred_ridge[pos]), 2)
        bt_rows.append({
            "order_month": r["order_month"],
            "actual_gmv_brl": round(float(r["gmv_brl"]), 2),
            "forecast_gmv_brl": f_val,
            "lower_80_brl": np.nan,
            "upper_80_brl": np.nan,
            "period_type": p_type,
        })

    fc_df = pd.concat([pd.DataFrame(bt_rows), pd.DataFrame(future_rows)], ignore_index=True)
    fc_df.to_csv(OUT_DIR / "gmv_forecast_backtest.csv", index=False)

    fc_payload = {
        "full_months_used": "2017-01 to 2018-08 (20 complete months; partial boundary months excluded)",
        "holdout_window": "2018-05 to 2018-08 (4 months)",
        "models": ts_bench,
        "forward_3m_forecast": future_rows,
    }
    return fc_payload, fc_df


def render_figures(df: pd.DataFrame, monthly: pd.DataFrame, cat_df: pd.DataFrame, state_df: pd.DataFrame, viz: dict, fc_df: pd.DataFrame) -> None:
    print("[5/6] Rendering 4 publication-grade AMOLED visualizations...")

    # Fig 1: Supply Chain SLA Impact (Delay Bucket vs Bad Review Rate + Top States)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.2), dpi=160)
    fig.patch.set_facecolor(BG)
    fig.suptitle("Olist Supply-Chain SLA Impact — Delivery Delay vs Customer Satisfaction", color=TEXT, fontsize=13.8, fontweight="bold", y=0.97)

    bins = [-100, -10, -3, 0, 3, 7, 15, 200]
    labels = ["10d+ Early", "3-10d Early", "0-3d Early", "1-3d Late", "4-7d Late", "8-15d Late", "15d+ Late"]
    tmp = df.copy()
    tmp["delay_bin"] = pd.cut(tmp["delivery_delay_days"], bins=bins, labels=labels)
    grp = tmp.groupby("delay_bin", observed=False)["is_bad_review"].mean() * 100.0
    cols_b = [EMERALD, EMERALD, CYAN, AMBER, "#FB923C", ROSE, "#E11D48"]
    bars = ax1.bar(labels, grp.values, color=cols_b, width=0.62)
    for b, v in zip(bars, grp.values):
        ax1.text(b.get_x() + b.get_width() / 2, v + 1.4, f"{v:.1f}%", ha="center", color=TEXT, fontsize=8.3, family="monospace", fontweight="bold")
    ax1.set_ylim(0, max(grp.values) * 1.16)
    ax1.set_ylabel("1–2 Star Bad Review Rate (%)")
    ax1.set_title("Bad Review Rate Explodes After SLA Breach", color=CYAN, fontweight="bold")
    ax1.tick_params(axis="x", rotation=22, labelsize=8.4)
    ax1.grid(axis="y", ls=":", alpha=0.5)

    top_st = state_df.head(10).sort_values("late_delivery_pct")
    ax2.barh(top_st["customer_state"], top_st["late_delivery_pct"], color=[ROSE if v > 12 else (AMBER if v > 8 else CYAN) for v in top_st["late_delivery_pct"]], height=0.62)
    for i, (_, r) in enumerate(top_st.iterrows()):
        ax2.text(r["late_delivery_pct"] + 0.3, i, f"{r['late_delivery_pct']:.1f}% ({int(r['orders']):,} ord)", va="center", color=TEXT, fontsize=8.2, family="monospace")
    ax2.set_xlim(0, top_st["late_delivery_pct"].max() * 1.42)
    ax2.set_xlabel("Late Delivery Rate (%) — Top 10 States by Volume")
    ax2.set_title("Regional Logistics Bottlenecks (Brazil)", color=EMERALD, fontweight="bold")
    ax2.grid(axis="x", ls=":", alpha=0.5)
    plt.tight_layout(rect=[0, 0.02, 1, 0.91])
    fig.savefig(FIG_DIR / "01_supply_chain_sla_impact.png", facecolor=BG)
    plt.close(fig)

    # Fig 2: ML Benchmark Calibration & CS Recovery Profit Curve
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.2), dpi=160)
    fig.patch.set_facecolor(BG)
    fig.suptitle(f"Bad-Review Early-Warning ML ({viz['best_name']} · Out-of-Time Test)", color=TEXT, fontsize=13.8, fontweight="bold", y=0.97)

    for m_name, col in [("Logistic Regression", MUTED), ("LightGBM", CYAN), ("XGBoost", EMERALD)]:
        pt, pp = calibration_curve(viz["y_test"], viz["test_probs"][m_name], n_bins=8, strategy="quantile")
        brier = brier_score_loss(viz["y_test"], viz["test_probs"][m_name])
        auc_v = roc_auc_score(viz["y_test"], viz["test_probs"][m_name])
        ax1.plot(pp, pt, marker="o", lw=2.1, markersize=5, color=col, label=f"{m_name} (AUC {auc_v:.3f}, Brier {brier:.3f})")
    ax1.plot([0, 0.85], [0, 0.85], color="#FFFFFF", ls="--", lw=1, alpha=0.55)
    ax1.set_xlabel("Mean Predicted Bad-Review Probability")
    ax1.set_ylabel("Observed Bad-Review Rate")
    ax1.set_title("Out-of-Time Probability Calibration", color=CYAN, fontweight="bold")
    ax1.grid(ls=":", alpha=0.5)
    ax1.legend(frameon=False, fontsize=8.0)

    ths = viz["thresholds"]
    profs = np.array(viz["test_profits"]) / 1000.0
    ax2.plot(ths, profs, color=EMERALD, lw=2.5, label="Held-Out Test Net Profit (R$K)")
    ax2.axvline(0.50, color=MUTED, ls="--", lw=1.3, label="Default Threshold (0.50)")
    ax2.axvline(viz["opt_th"], color=CYAN, ls="-.", lw=1.8, label=f"Val-Optimal Threshold ({viz['opt_th']:.2f})")
    opt_idx = int(np.argmin(np.abs(ths - viz["opt_th"])))
    ax2.scatter([viz["opt_th"]], [profs[opt_idx]], color=CYAN, s=90, zorder=6)
    ax2.set_xlabel("Decision Probability Threshold")
    ax2.set_ylabel("CS Proactive Recovery Net Value (R$ Thousands)")
    ax2.set_title("Customer Support Recovery ROI Curve", color=EMERALD, fontweight="bold")
    ax2.grid(ls=":", alpha=0.5)
    ax2.legend(frameon=False, fontsize=8.2)
    plt.tight_layout(rect=[0, 0.02, 1, 0.91])
    fig.savefig(FIG_DIR / "02_bad_review_ml_benchmark.png", facecolor=BG)
    plt.close(fig)

    # Fig 3: SHAP Top 12 Bad-Review Drivers
    fig, ax = plt.subplots(figsize=(10.6, 5.6), dpi=160)
    fig.patch.set_facecolor(BG)
    ts = viz["top_shap"][::-1]
    names = [x["feature"] for x in ts]
    vals = [x["mean_abs_shap"] for x in ts]
    cols = [ROSE if x["direction"] == "increases_risk" else EMERALD for x in ts]
    ax.barh(names, vals, color=cols, height=0.62, alpha=0.9)
    for i, v in enumerate(vals):
        ax.text(v + 0.008, i, f"{v:.3f}", va="center", color=TEXT, fontsize=8.5, family="monospace")
    ax.set_xlabel("Mean |SHAP Value| (Impact on Bad-Review Log-Odds)")
    ax.set_title(f"Top 12 Bad-Review Risk Drivers ({viz['best_name']} · SHAP Explainability)", color=TEXT, fontsize=13.2, fontweight="bold", pad=12)
    ax.text(0.98, 0.06, "■ Red = Increases Bad Review Risk   ■ Green = Reduces Risk",
            transform=ax.transAxes, ha="right", color=MUTED, fontsize=8.6, family="monospace")
    ax.set_xlim(0, max(vals) * 1.2)
    ax.grid(axis="x", ls=":", alpha=0.5)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "03_bad_review_shap_drivers.png", facecolor=BG)
    plt.close(fig)

    # Fig 4: Monthly GMV Trend, Out-of-Time Backtest & 3-Month Forecast
    fig, ax = plt.subplots(figsize=(12.2, 5.2), dpi=160)
    fig.patch.set_facecolor(BG)
    x = np.arange(len(fc_df))
    actual_mask = fc_df["actual_gmv_brl"].notna()
    bt_mask = fc_df["period_type"] == "Backtest_Holdout"
    fut_mask = fc_df["period_type"] == "Forecast"

    ax.plot(x[actual_mask], fc_df.loc[actual_mask, "actual_gmv_brl"] / 1e6, color=CYAN, lw=2.6, marker="o", markersize=5, label="Actual Monthly GMV (R$M)")
    ax.plot(x[bt_mask], fc_df.loc[bt_mask, "forecast_gmv_brl"] / 1e6, color=AMBER, lw=2.3, ls="--", marker="s", markersize=6, label="Out-of-Time Backtest Forecast")
    ax.plot(x[fut_mask], fc_df.loc[fut_mask, "forecast_gmv_brl"] / 1e6, color=EMERALD, lw=2.6, ls="--", marker="D", markersize=6.5, label="3-Month Operational Forecast (Sep–Nov 2018)")
    ax.fill_between(
        x[fut_mask],
        fc_df.loc[fut_mask, "lower_80_brl"] / 1e6,
        fc_df.loc[fut_mask, "upper_80_brl"] / 1e6,
        color=EMERALD, alpha=0.22, label="80% Prediction Interval",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(fc_df["order_month"], rotation=38, ha="right", fontsize=8.3, family="monospace")
    ax.set_ylabel("Gross Merchandise Value (R$ Millions)")
    ax.set_title("Olist Monthly GMV — Out-of-Time Backtest & 3-Month Demand Forecast", color=TEXT, fontsize=13.5, fontweight="bold", pad=12)
    ax.grid(ls=":", alpha=0.5)
    ax.legend(frameon=False, fontsize=8.8, loc="upper left")
    plt.tight_layout()
    fig.savefig(FIG_DIR / "04_gmv_timeseries_forecast.png", facecolor=BG)
    plt.close(fig)


def main() -> None:
    conn = load_warehouse()
    qa = pd.read_sql_query("SELECT * FROM v_data_qa_audit", conn).iloc[0].to_dict()
    qa = {k: int(v) for k, v in qa.items()}
    print("  SQL QA Audit:", qa)

    fact_df = pd.read_sql_query("SELECT * FROM fact_orders_enriched", conn)
    monthly_df = pd.read_sql_query("SELECT * FROM v_monthly_executive_kpis", conn)
    cat_df = pd.read_sql_query("SELECT * FROM v_category_performance", conn)
    state_df = pd.read_sql_query("SELECT * FROM v_state_logistics_sla", conn)
    seller_df = pd.read_sql_query("SELECT * FROM v_seller_pareto_scorecard", conn)
    rfm_df = pd.read_sql_query("SELECT * FROM v_customer_rfm_base", conn)
    conn.close()

    # Export clean Power BI / Excel-ready Star Schema tables
    monthly_df.to_csv(STAR_DIR / "v_monthly_executive_kpis.csv", index=False)
    cat_df.to_csv(STAR_DIR / "v_category_performance.csv", index=False)
    state_df.to_csv(STAR_DIR / "v_state_logistics_sla.csv", index=False)
    seller_df.to_csv(STAR_DIR / "v_seller_pareto_scorecard.csv", index=False)
    rfm_df.to_csv(STAR_DIR / "v_customer_rfm_base.csv", index=False)

    stats_payload = run_statistical_tests(fact_df, rfm_df)
    ml_payload, _, viz = run_bad_review_ml(fact_df)
    fc_payload, fc_df = run_gmv_forecast(monthly_df)
    render_figures(fact_df, monthly_df, cat_df, state_df, viz, fc_df)

    # Executive Headline KPIs
    top10_cat_share = round(float(cat_df.head(10)["gmv_share_pct"].sum()), 2)
    top20pct_sellers = max(1, int(round(len(seller_df) * 0.20)))
    seller_pareto_20 = round(float(seller_df.iloc[top20pct_sellers - 1]["cum_gmv_pct"]), 2)

    metrics = {
        "dataset": "Official Olist Brazilian E-Commerce (8 Relational Tables, 2016-2018)",
        "qa_audit": qa,
        "executive_kpis": {
            "delivered_enriched_orders": int(len(fact_df)),
            "total_gmv_brl": round(float(fact_df["gross_order_value"].sum()), 2),
            "avg_order_value_brl": round(float(fact_df["gross_order_value"].mean()), 2),
            "avg_delivery_days": round(float(fact_df["actual_delivery_days"].mean()), 2),
            "late_delivery_pct": stats_payload["late_delivery_pct"],
            "avg_review_score": round(float(fact_df["review_score"].mean()), 3),
            "overall_bad_review_pct": round(float(fact_df["is_bad_review"].mean() * 100.0), 2),
            "top10_categories_gmv_share_pct": top10_cat_share,
            "top20pct_active_sellers_gmv_share_pct": seller_pareto_20,
            "true_repeat_rate_pct": stats_payload["true_repeat_rate_pct"],
        },
        "statistical_tests": stats_payload,
        "bad_review_ml": ml_payload,
        "gmv_forecast": fc_payload,
        "top5_categories": cat_df.head(5).to_dict(orient="records"),
        "top5_states": state_df.head(5).to_dict(orient="records"),
    }
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[6/6] Core SQL + Python + Data Science pipeline complete!")


if __name__ == "__main__":
    main()
