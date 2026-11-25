"""Reproducible downloader for the 8 official Olist Brazilian E-Commerce CSVs."""

from pathlib import Path
import requests

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets"
FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]

if __name__ == "__main__":
    for f in FILES:
        out = RAW_DIR / f
        r = requests.get(f"{BASE}/{f}", timeout=60)
        r.raise_for_status()
        out.write_bytes(r.content)
        print(f"Downloaded {f} ({len(r.content)/1024/1024:.2f} MB)")
