# Project Story — Olist Supply Chain — SLA Risk & GMV Forecasting (SQL + Excel + Python + Data Science)
## قصة بناء المشروع الجامع: ليه عملناه، إزاي اتبنى، وإيه الأسئلة والتحديات الحقيقية اللي واجهتنا؟

---

## 1. Why Did We Build This Project? (ليه عملنا المشروع ده؟)

Most portfolio projects show only *one* isolated skill — either a standalone SQL script, an isolated Excel dashboard, or a Kaggle notebook disconnected from real business operations. In real companies, a senior Data Analyst / Analytics Engineer owns the **entire decision chain**:
1. **SQL Data Warehouse:** Turning messy multi-table operational CSVs into a clean, zero-duplication Star Schema.
2. **Python Statistical Validation:** Proving causal business drivers with real hypothesis tests before building models.
3. **Data Science (ML + Time Series):** Building calibrated predictive systems (both Classification and Forecasting) validated strictly **Out-of-Time** and tied directly to **financial ROI**.
4. **Executive Excel Deliverable:** Packaging the results into a live formula-driven `.xlsx` dashboard + **What-If Simulator** that a VP of Operations can actually open and play with on Monday morning!

**بالعربي:**
أغلب مشاريع البروتفوليو بتعرض أداة واحدة بس منفصلة (يا SQL لوحده، يا Excel لوحده، يا Notebook ML ملوش علاقة بالشركة). لكن في الواقع العملي، محلل البيانات القوي بيمسك **السلسلة كاملة من الأول للآخر**:
1. **SQL:** يربط 8 جداول حقيقية بدون أخطاء تكرار (Fan-out) ويبني Star Schema.
2. **Python Statistics:** يثبت بالأدلة الإحصائية إيه السبب الحقيقي وراء شكاوى العملاء.
3. **Data Science:** يبني موديلين حقيقيين (توقع التقييم السيئ + توقع الإيرادات الشهرية) بتقسيم زمني صارم وربط مباشر بالفلوس (ROI).
4. **Excel:** يسلّم الإدارة ملف `.xlsx` حي بمعادلات ديناميكية ورسوم بيانية و **What-If Simulator** يقدر المدير يغيّر فيه الافتراضات ويشوف الأثر المالي لحظياً.

---

## 2. How Was It Built? (إزاي اتبنى خطوة بخطوة؟)

### Stage 1 — SQLite Star Schema Warehouse (`sql/01_olist_warehouse_views.sql`)
- Downloaded **8 official relational tables** directly from Olist's official GitHub repo (**99,441 raw orders**, **112,650 item lines**, **32,951 products**, **3,095 sellers**).
- Pre-aggregated `order_items`, `order_payments`, and `order_reviews` into staging views at strict `order_id` grain *before* joining dimensions, producing `fact_orders_enriched` (**95,824 delivered orders**, verified `COUNT(*) == COUNT(DISTINCT order_id)`).
- Built SQL Window Function views for monthly MoM growth, 3-month rolling GMV, category Pareto cumulative share (**top 10 categories = 62.44% of R$15.29M GMV**), regional SLA bottlenecks, seller Pareto quintiles (**top 20% active sellers = 64.35% of GMV**), and true buyer RFM.

### Stage 2 — Python Statistical Causality & Retention Analysis (`src/run_pipeline.py`)
- Proved with **Chi-Square = 12,696.53 (`p < 1e-300`)** and **Mann-Whitney U (`p < 1e-300`)** that late deliveries trigger **53.99%** bad reviews (1–2 stars) vs only **9.19%** for on-time orders (**5.88x Relative Risk**), dropping average ratings from **4.29★** to **2.57★**.
- Showed the exact SLA cliff: bad reviews jump from **11.2%** (`0–3d early`) → **19.2%** (`1–3d late`) → **61.3%** (`4–7d late`) → **78.5%** (`8–15d late`)!

### Stage 3 — Data Science: Two Out-of-Time Models
- **Model A (Bad-Review Early Warning):** Chronological split (`Train <=2018-03`, `Val 2018-04..05`, `Test >=2018-06`). **LightGBM** won on Validation PR-AUC (**0.3969** vs Logistic **0.3551**), achieving **0.3093 Test PR-AUC**, **0.0777 Brier**, and lifting proactive CS recovery net profit by **+45.4%** (**R$18,270 vs R$12,567** at validation-optimal threshold `0.23`).
- **Model B (Monthly GMV Time-Series Forecast):** Evaluated on the final 4 complete months (`2018-05..08`). **Ridge Damped-Trend (`log1p(t)`) + Seasonality** achieved **3.50% MAPE** (MAE **R$37,327**), beating both **Naive Last-Month (`3.86%`)** and **3-Month Moving Average (`7.51%`)**, and forecasted November 2018 Black Friday GMV at **R$1.33M**.

### Stage 4 — Boardroom Excel Workbook (`src/build_excel_workbook.py`)
- Built `outputs/Olist_Executive_Analytics_Workbook.xlsx` with 6 structured tabs, **50+ live formulas**, conditional formatting, 2 embedded Excel charts, a **What-If SLA Simulator**, and a Top-100 High-Risk CS Action Queue — all verified automatically by `tests/test_pipeline.py`.

---

## 3. Six Real Data Traps & Engineering Challenges We Caught & Solved! (أهم 6 تحديات حقيقية واجهتنا وإزاي حليناها)

### Trap 1 — Multi-Table SQL Fan-Out Duplication (`orders × items × payments × reviews`)
- **The Problem:** Joining `raw_orders` directly to `order_items` (112,650 rows), `order_payments` (split payments), and `order_reviews` (**547 orders have multiple reviews!**) multiplies GMV and inflates order counts silently.
- **Our Fix:** Built dedicated pre-aggregation staging views (`stg_order_items_agg`, `stg_payments_agg`, `stg_reviews_agg`) at `order_id` grain and enforced `assert COUNT(*) == COUNT(DISTINCT order_id)` inside `tests/test_pipeline.py`.

### Trap 2 — The Famous Olist `customer_id` vs `customer_unique_id` Retention Illusion
- **The Problem:** `olist_orders_dataset` has **99,441** unique `customer_id` values — if an analyst groups by `customer_id`, repeat purchase rate looks like **0.00%**!
- **Our Fix:** Joined `olist_customers_dataset` and grouped strictly by `customer_unique_id` (**92,747** delivered real buyers), uncovering the true **2.98%** repeat purchase rate (`2,764` repeat buyers) — proving Olist operated primarily as a one-time marketplace acquisition engine.

### Trap 3 — Multicollinearity Corrupted Linear SHAP Explanations!
- **The Problem:** On our first run, **Logistic Regression** won slightly on Validation ROC-AUC (`0.7368` vs LightGBM `0.7305`), yet its SHAP chart showed `actual_delivery_days` as *reducing* bad-review risk (`-1.48`) while `carrier_transit_days` (`+1.35`) and `seller_dispatch_days` (`+0.66`) *increased* risk! Why? Because `actual_delivery_days == seller_dispatch_days + carrier_transit_days` (exact linear collinearity!).
- **Our Fix:**
  1. Removed redundant `actual_delivery_days` from the ML feature vector (keeping the two independent legs: `seller_dispatch_days` + `carrier_transit_days` + `delivery_delay_days`).
  2. Switched model selection to **Validation PR-AUC** (the proper metric for `~10–13%` imbalanced classification).
- **Result:** **LightGBM** won cleanly (**0.3969** Val PR-AUC, **0.3093** Test PR-AUC vs Logistic **0.2698**), CS Recovery Net Profit jumped from **R$14,490** → **R$18,270**, and every top SHAP driver became 100% causally faithful (`delay_x_items`, `item_count`, `delivery_delay_days`, `seller_dispatch_days`, `carrier_transit_days`).

### Trap 4 — Real-World Out-of-Time Concept Drift (Summer 2018 SLA Shift!)
- **The Question:** Why did every model achieve `~0.730–0.736` ROC-AUC on `Val (2018-04..05)` but drop to `~0.688–0.690` on `Test (>=2018-06)`?
- **The Diagnosis:** We audited late-delivery prevalence across splits and proved real operational drift:
  - `Train (<=2018-03)`: **9.02%** late deliveries (`13.97%` bad reviews)
  - `Val (2018-04..05)`: **6.69%** late deliveries (`11.25%` bad reviews)
  - `Test (>=2018-06)`: **5.40%** late deliveries (`9.72%` bad reviews)
  As Brazil's postal bottlenecks eased and Olist padded estimated dates, logistics delays became rarer — leaving harder-to-predict product-quality complaints as a larger share of remaining bad reviews. Keeping a strict chronological split revealed this real production risk honestly instead of hiding it with a random split!

### Trap 5 — Why Linear Trend Forecasting Failed (`7.87%` MAPE) & How Damped Trend Beat Naive (`3.50%` MAPE)!
- **The Problem:** On our first forecast backtest, `Ridge` with linear time index `t` scored **7.87% MAPE**, losing badly to **Naive Last-Month (`3.86%`)**! Why? Because Olist grew 10x in 2017 (`R$0.12M → R$1.14M`) and then **plateaued around `R$1.0M/month` in 2018** — linear `t` extrapolated 2017 hyper-growth straight into mid-2018!
- **Our Fix:** Replaced linear `t` with a **damped logarithmic trend `log1p(t)`** alongside `lag1`, `roll3`, and Black Friday seasonality. Holdout MAPE dropped from **7.87% → 3.50%** (MAE **R$37,327**), beating both **Naive Last-Month (`3.86%`)** and **3-Month Moving Avg (`7.51%`)**!

### Trap 6 — Incomplete Boundary Months & Untranslated Portuguese Categories
- **The Data Reality:** Raw Olist orders include partial months (`2016-09..12` and `2018-09..10`) plus **13 products** across 2 Portuguese categories missing from `product_category_name_translation.csv` and **8 delivered orders** with null delivery timestamps.
- **Our Fix:** Translated the 2 missing categories inside `dim_products`, filtered null delivery dates cleanly in SQL, and restricted the time-series engine strictly to the **20 complete calendar months (`2017-01` to `2018-08`)**.

---

## 4. What Would We Deploy Next in Production? (الخطوة الجاية في الإنتاج)
- **Live Power BI Direct Connection:** Point Power BI directly at `outputs/star_schema/*.csv` (already modeled at clean Fact/Dim grain) for automated daily refresh.
- **Real-Time Dispatch Webhook:** Trigger the LightGBM model as soon as `seller_dispatch_days` exceeds 4 days or carrier tracking stalls in Rio de Janeiro (`RJ`), automatically opening a proactive Customer Support ticket *before* the package arrives late.
