# Architecture

Related: `PRD.md` (what and why), `rules.md` (constraints), `memory.md` (data facts).

## 1. Overview
An offline pipeline prepares data and trains the delay model. A small in-process engine computes scenarios on demand. Streamlit only displays results.

```mermaid
flowchart LR
    CSV[Raw CSV] --> V[Validate] --> C[Clean + date correction]
    R[Reference: factories, products, state centroids] --> F
    C --> F[Features + distances]
    F --> M[Delay model<br/>ship mode]
    F --> K[Clustering]
    CFG[assumptions.yaml] --> S
    M --> S[Scenario engine]
    F --> S
    S --> O[Optimiser + risk scoring]
    O --> UI[Streamlit app]
    K --> UI
```

## 2. Stack
Python 3.11+, pandas, NumPy, scikit-learn, joblib, PyYAML, Streamlit, Plotly, pytest. Pin exact versions in `requirements.txt` at setup. No database and no external API in v1.

## 3. Repository layout
```
├── app/
│   ├── Home.py
│   ├── pages/            1_Simulator, 2_What_If, 3_Recommendations, 4_Risk_Impact
│   └── components/       filters, kpi_cards, route_map, assumption_strip
├── src/nassau/
│   ├── data/             load.py, validate.py, clean.py
│   ├── features/         geo.py, build.py
│   ├── models/           train.py, evaluate.py, predict.py
│   ├── clustering/       routes.py
│   ├── engine/           transit.py, scenario.py, optimize.py, risk.py
│   └── config.py
├── config/               assumptions.yaml
├── data/
│   ├── raw/              Nassau_Candy_Distributor.csv  (not committed)
│   ├── reference/        factories.csv, products.csv, state_centroids.csv
│   └── processed/        orders.parquet
├── artifacts/            model.joblib, metrics.json, clusters.parquet
├── notebooks/            eda.ipynb
├── reports/              research_paper.md, executive_summary.md
├── tests/
└── docs/                 these six documents
```
`src/` never imports Streamlit, so all logic is testable without the UI.

## 4. Data layer
### 4.1 Validation (stop on failure)
Expected 18 columns, unique `Row ID`, dates parse as `DD-MM-YYYY`, `Sales − Cost = Gross Profit` within 0.01, every `Product ID` and `State/Province` found in reference tables.

### 4.2 Cleaning
- `order_id_year` = second segment of `Order ID`.
- **Date correction (assumption A1):**
  `lead_days = (ship_date − 2000 days) − (order_date − (order_date.year − order_id_year) years)`
- Keep the raw dates and `raw_lead_days`. Add `lead_flag` for values outside 0–7 (currently 4 rows). Do not delete them.
- Read `Postal Code` as text and left-pad 4-digit US codes to 5.
- Join on `Product ID`, never product name.

### 4.3 Reference tables
| Table | Columns |
|---|---|
| `factories` | factory_id (LON, WCK, SGS, SEC, OTH), name, lat, lon |
| `products` | product_id, name, division (from CSV), current_factory_id |
| `state_centroids` | state_province, country, lat, lon (59 rows; source to be recorded) |

### 4.4 Processed row
Order keys, dates, `lead_days`, ship mode, region, state, product, current factory, `distance_mi`, sales, units, cost, gross profit.

## 5. Models
- **Target:** `lead_days` (corrected).
- **Candidates:** ship-mode mean (baseline), Linear Regression, Random Forest, Gradient Boosting.
- **Features:** ship mode, region, product, factory, distance. The extra features are kept in the comparison to test for signal.
- **Encoding:** one-hot for categories; standardise numerics for linear regression.
- **Validation:** 5-fold `GroupKFold` on `Order ID`, so lines from one order stay in one fold. Also report a time holdout: train on `order_id_year` 2021–2023, test on 2024.
- **Selection:** choose the simplest model within 0.02 days RMSE of the best.

Profiling result: all models tie at about MAE 0.80, RMSE 1.00, R² 0.67. Expect the ship-mode baseline to be selected.

## 6. Scenario engine
For product *p*, candidate factory *f*, current factory *c*, destination *d*, ship mode *m*:

**Distance:** haversine miles from factory to state centroid, unit-weighted when aggregated.

**Time (assumption A2):**
```
est_days(f) = max(0, baseline_days(m) + (dist(f,d) − dist(c,d)) / miles_per_day)
```
The current assignment therefore reproduces the observed baseline, and only the *difference* depends on the assumption.

**Profit change:**
```
Δprofit = units × freight_rate × (dist_c − dist_f)
        + units × unit_cost × (cost_index_c − cost_index_f)
```
Switching cost is one-time and shown separately, not netted into Δprofit.

**Defaults in `config/assumptions.yaml` (all placeholders):**

| Key | Default | Range |
|---|---|---|
| `miles_per_day` | 500 | 300–800 |
| `freight_rate_usd_per_unit_mile` | 0.0001 | 0–0.0005 |
| `factory_cost_index` | 1.0 each | 0.8–1.2 |
| `capacity_cap_multiple` (of current units) | 1.5 | 1.0–unlimited |
| `switching_cost_usd` | 0 | user input |
| `compatibility` | factory already makes that division | editable matrix |
| `min_support_lines` | 30 | user input |

With equal cost indices, shorter distance always means higher profit, so speed and profit never conflict. The priority slider only has a meaningful effect once cost indices differ. The UI says so.

## 7. Optimiser
1. Enumerate product × factory moves (15 × 4 = 60; with dual-sourcing, factory pairs as well).
2. Filter by compatibility, then by capacity cap.
3. Normalise lead-time gain `S` and profit change `P` across candidates.
4. `score = w·S + (1 − w)·P`, where `w` is the slider (1 = speed).
5. Return the top N with positive score.

v1 evaluates one move at a time, so capacity is checked per move, not across the whole list. The UI states that recommendations are not cumulative.

## 8. Risk and confidence
**High-risk if any of:** Δprofit < 0 · fewer than `min_support_lines` · exceeds capacity cap · sign of the gain or rank flips within assumption ranges.

`capability_unverified` is a separate flag, carried on every move until the business confirms it. It is not high-risk by itself, or every move would be.

**Confidence** `= 0.4·min(1, lines/100) + 0.4·stability + 0.2·feasibility`
- `stability`: share of sensitivity-grid points (transit speed × freight rate × cost index) where the move stays beneficial.
- `feasibility`: 1 if verified by the business, else 0.5.
- High ≥ 0.75, Medium ≥ 0.50, else Low. Capped at Medium while A2 is unvalidated.

## 9. Clustering
Route = factory × state × ship mode. Features: distance, order lines, units, mean delay minus ship-mode mean, gross margin. Standardise, then K-means with k chosen by silhouette score. Delay barely varies by route once ship mode is removed, so clusters will mainly describe distance, volume and margin. "Congested" means high volume on long routes; it is not a capacity measure.

## 10. Interfaces
```python
load_orders(path) -> DataFrame
clean_orders(df) -> DataFrame
add_distances(df, factories, centroids) -> DataFrame
predict_days(ship_mode) -> float
simulate(product_id, filters, assumptions) -> DataFrame   # one row per factory
recommend(filters, weight, top_n, assumptions) -> DataFrame
assess_risk(scenarios, assumptions) -> DataFrame
```
`simulate` returns: factory_id, feasible, reason, distance_mi, distance_change_pct, est_days, days_change_pct, profit_change_usd, confidence, risk_flags.

## 11. Performance, deployment, testing
- Data is small, so scenarios are computed live; cache data and model with `st.cache_data` and `st.cache_resource`.
- `python -m nassau.models.train` builds artifacts; `streamlit run app/Home.py` serves the app.
- A public deployment must not publish the raw CSV. Ship an aggregated file without customer fields.
- Tests: date rule, validation, haversine, current-factory scenario shows zero change, compatibility and capacity filters, slider extremes, deterministic output.
