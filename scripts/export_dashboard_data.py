"""Compile real Olist CSV outputs & metrics.json into compact docs/dashboard_data.json for GitHub Pages Live Dashboard."""

import json
import math
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
STAR_DIR = OUT_DIR / "star_schema"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def clean_val(v):
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def df_records(df: pd.DataFrame) -> list[dict]:
    recs = []
    for row in df.to_dict(orient="records"):
        recs.append({k: clean_val(v) for k, v in row.items()})
    return recs


def main() -> None:
    metrics = json.loads((OUT_DIR / "metrics.json").read_text(encoding="utf-8"))
    # Clean NaN in forward_3m_forecast
    for row in metrics.get("gmv_forecast", {}).get("forward_3m_forecast", []):
        for k, v in list(row.items()):
            row[k] = clean_val(v)

    monthly = pd.read_csv(STAR_DIR / "v_monthly_executive_kpis.csv")
    categories = pd.read_csv(STAR_DIR / "v_category_performance.csv")
    states = pd.read_csv(STAR_DIR / "v_state_logistics_sla.csv")
    sellers = pd.read_csv(STAR_DIR / "v_seller_pareto_scorecard.csv")
    forecast = pd.read_csv(OUT_DIR / "gmv_forecast_backtest.csv")
    queue = pd.read_csv(OUT_DIR / "cs_high_risk_action_queue.csv")

    # Seller quintile summary + top 50 sellers
    quintiles = (
        sellers.groupby("gmv_quintile", as_index=False)
        .agg(
            sellers=("seller_id", "count"),
            orders=("orders", "sum"),
            gmv_brl=("gmv_brl", "sum"),
            avg_late_pct=("late_delivery_pct", "mean"),
            avg_bad_rev_pct=("bad_review_pct", "mean"),
        )
        .sort_values("gmv_quintile")
    )
    total_sell_gmv = quintiles["gmv_brl"].sum()
    quintiles["gmv_share_pct"] = (quintiles["gmv_brl"] / total_sell_gmv * 100).round(2)
    quintiles["gmv_brl"] = quintiles["gmv_brl"].round(2)
    quintiles["avg_late_pct"] = quintiles["avg_late_pct"].round(2)
    quintiles["avg_bad_rev_pct"] = quintiles["avg_bad_rev_pct"].round(2)

    top_sellers = sellers.head(50).copy()
    top_sellers["seller_short"] = top_sellers["seller_id"].str.slice(0, 10)

    # Compact queue (500 real high-risk orders)
    q_slim = queue[
        [
            "order_id",
            "order_date",
            "customer_state",
            "seller_state",
            "category_en",
            "gross_order_value",
            "actual_delivery_days",
            "delivery_delay_days",
            "is_late_delivery",
            "item_count",
            "review_score",
            "is_bad_review",
            "bad_review_prob",
            "cs_action_flag",
        ]
    ].copy()
    q_slim["order_short"] = q_slim["order_id"].str.slice(0, 10)
    q_slim = q_slim.drop(columns=["order_id"])
    q_slim["bad_review_prob"] = q_slim["bad_review_prob"].round(4)

    payload = {
        "metrics": metrics,
        "monthly": df_records(monthly),
        "forecast": df_records(forecast),
        "categories": df_records(categories),
        "states": df_records(states),
        "seller_quintiles": df_records(quintiles),
        "top_sellers": df_records(
            top_sellers[
                [
                    "seller_short",
                    "seller_state",
                    "orders",
                    "gmv_brl",
                    "avg_dispatch_days",
                    "late_delivery_pct",
                    "avg_review_score",
                    "bad_review_pct",
                    "gmv_quintile",
                    "cum_gmv_pct",
                ]
            ]
        ),
        "queue": df_records(q_slim),
    }

    out_path = DOCS_DIR / "dashboard_data.json"
    out_path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Exported Olist dashboard JSON -> {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
