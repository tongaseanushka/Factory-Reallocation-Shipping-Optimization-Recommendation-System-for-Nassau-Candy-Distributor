# Factory Reallocation and Shipping Optimization for Nassau Candy Distributor: Empirical Findings, Delay Modeling Limits, and Scenario Analysis

**Date:** 2026-12-25 · **System Version:** v1.0 · **Scope:** 10,194 order lines (2021–2024 order IDs; 5 factories; 15 products)

---

## Abstract

Nassau Candy Distributor assigns its 15 candy products to five U.S. factories using static legacy rules. Cross-country shipping patterns—such as manufacturing chocolate bars in Arizona (`Lot's O' Nuts`) for Atlantic customers and in Georgia (`Wicked Choccy's`) for Pacific customers—yield a measured unit-weighted great-circle shipping distance of **1,249.03 miles** across all 38,654 units (**1,261.82 miles** for Chocolate).

This paper documents the end-to-end data pipeline, exploratory analysis, predictive modeling of order-to-ship delay, route clustering, and scenario optimization engine. Two empirical findings shape the entire system design:
1. Raw `Ship Date - Order Date` spans 904–1,642 days due to an apparent multi-year date encoding offset; applying date correction assumption **A1** recovers realistic 0–7 day order-to-ship delays on 10,190 of 10,194 rows.
2. Across 5-fold `GroupKFold` cross-validation on `Order ID`, a simple ship-mode mean baseline achieves **MAE = 0.8035 days, RMSE = 0.9967 days, R² = 0.6734**, tying Linear Regression (`RMSE = 0.9988`), Random Forest (`RMSE = 1.0159`), and Gradient Boosting (`RMSE = 0.9956`). Because `Ship Date` records factory dispatch rather than customer arrival, distance and factory location carry near-zero predictive signal for historical order-to-ship delay (`Pearson r = 0.006382`).

Consequently, the system strictly separates **measured** metrics (great-circle distances, unit volumes, gross margins, and ship-mode dispatch baselines) from **estimated** metrics (transit-time reductions and profit changes computed under explicit, editable assumptions **A2** and placeholder cost/capacity parameters). Under default placeholders, moving individual `Lot's O' Nuts` bars to `Wicked Choccy's` cuts distance by **8.83%–10.07%**, whereas regional dual-sourcing of all five Wonka Bars across both chocolate plants (`LON + WCK`) reduces chocolate shipping distance by **48.19%** (`1,261.82` to `653.81` miles) while keeping both facilities within a `1.5×` unit capacity cap.

---

## 1. Context and Problem Statement

Nassau Candy Distributor fulfills orders across 48 contiguous U.S. states, the District of Columbia, and 10 Canadian provinces (59 destinations) from five plants:

| Factory ID | Name | Latitude | Longitude | Current Products (CSV Division) | Current Units | Share of Units |
|---|---|---:|---:|---|---:|---:|
| `LON` | Lot's O' Nuts | 32.881893 | -111.768036 | 3 Chocolate bars | 21,412 | 55.39% |
| `WCK` | Wicked Choccy's | 32.076176 | -81.088371 | 2 Chocolate bars | 15,863 | 41.04% |
| `SEC` | Secret Factory | 41.446333 | -90.565487 | 1 Sugar, 2 Other | 884 | 2.29% |
| `OTH` | The Other Factory | 35.117500 | -89.971107 | 1 Sugar, 1 Other | 388 | 1.00% |
| `SGS` | Sugar Shack | 48.119140 | -96.181150 | 5 Sugar (incl. `OTH-FIZ-56000`) | 107 | 0.28% |

Without a simulation engine, operations planners cannot quantify how reallocating products across factories affects haul distance, expected lead times, factory capacity load, or profit margin.

---

## 2. Data Profile and Limitations

### 2.1 Measured Dataset Facts
Validation and cleaning of `Nassau_Candy_Distributor.csv` confirm:
- **Completeness:** 10,194 order lines across 8,549 `Order ID`s (representing 5,111 base `<Country>-<Year>-<OrderNum>` customer orders), 15 `Product ID`s, zero missing values, and zero duplicate rows.
- **Financial Totals:** Total sales **$141,783.63**, total cost **$48,340.83**, total gross profit **$93,442.80** (`65.91%` portfolio margin), and **38,654** units. `Sales - Cost = Gross Profit` holds within machine precision (`max diff = 7.11e-15`). Unit price and unit cost are constant per `Product ID`.
- **Geographic Coverage:** 9,994 U.S. rows (49 states/DC; Alaska and Hawaii absent) and 200 Canadian rows (10 provinces). Regions: Pacific (3,253 rows, 12,466 units, 1,281.5 mi), Atlantic (2,986 rows, 11,159 units, 1,487.3 mi), Interior (2,335 rows, 8,820 units, 1,016.0 mi), and Gulf (1,620 rows, 6,209 units, 1,086.6 mi).
- **Ship Modes:** Standard Class (6,120 rows), Second Class (1,979), First Class (1,548), and Same Day (547).
- **Product Concentration:** Chocolate accounts for **9,844 rows (96.56%)** and **37,275 units (96.43%)**. By contrast, 7 products in Sugar and Other (`Laffy Taffy`, `SweeTARTS`, `Fizzy Lifting Drinks`, `Hair Toffee`, `Nerds`, `Everlasting Gobstopper`, `Fun Dip`) have **10 order lines or fewer**.

![Volume and Gross Profit by Product and Factory](figures/eda_volume_margin_by_product.png)

### 2.2 Critical Data Limitations
1. **Corrupted Date Offset (Assumption A1):** Raw `Order Date` spans `2024-01-02` to `2025-12-31`, while raw `Ship Date` spans `2026-06-30` to `2030-06-28`, producing raw delays of 904–1,642 days. Meanwhile, `Order ID` embeds years `2021`–`2024`. Applying `lead_days = (ship_date - 2000 days) - (order_date - (order_date.year - order_id_year) years)` places **10,190 rows in 0–7 days** and **4 Standard Class rows** at 8 or 11 days (`lead_flag = True`, retained in analysis). Because this offset was inferred empirically from the data, A1 remains an unconfirmed assumption.
2. **Dispatch vs. Delivery:** `Ship Date` measures warehouse dispatch, not customer delivery. As shown below, distance has no meaningful empirical effect on corrected order-to-ship delay.
3. **Missing Cost, Capacity, and Plant Capability Data:** The raw file contains no freight rates, plant-specific unit production costs, facility unit capacities, switching costs, or bill-of-materials capability matrices. All economic and capacity estimates rest on configurable placeholder assumptions in `config/assumptions.yaml`.
4. **Source Naming & Division Hygiene:** `Wonka Bar -Scrumdiddlyumptious` (`CHO-SCR-58000`) lacks a space after the hyphen, and `Fizzy Lifting Drinks` (`OTH-FIZ-56000`) carries `Division = Sugar` despite its `OTH-` ID prefix. All joins use `Product ID` and take division directly from the CSV, meaning `SGS` currently manufactures only `Sugar` products.
5. **Privacy & PII Hygiene:** Customer ID, city, and 449 zero-padded U.S. / 200 Canadian postal codes are stripped from `data/processed/orders.parquet`, UI views, and CSV exports.

![Raw vs Corrected Order-to-Ship Delay](figures/eda_delay_raw_vs_corrected.png)

---

## 3. Methodology

### 3.1 Coordinate System and Distance (Measured)
Great-circle distances (`distance_mi`) are computed via the haversine formula (`R = 3,958.7613` miles) from the five factory coordinates in `data/reference/factories.csv` to the 59 state/province centroids in `data/reference/state_centroids.csv` (Google Public Data canonical U.S. state centroids and GeoNames Canadian provincial centroids). Aggregate route and product distances are **unit-weighted**.

### 3.2 Order-to-Ship Delay Modeling (Measured Baseline)
Four estimators predict corrected `lead_days` using non-leaking features (`ship_mode`, `region`, `product_id`, `current_factory_id`, `distance_mi`):
- **Ship-mode mean baseline**
- **Linear Regression** (one-hot encoded categories + standardized numeric `distance_mi`)
- **Random Forest** (`200` trees, `min_samples_leaf=5`, `random_state=42`)
- **Gradient Boosting** (`150` estimators, `learning_rate=0.05`, `max_depth=3`, `random_state=42`)

Validation uses 5-fold `GroupKFold` grouped on `order_id` plus a temporal holdout training on `order_id_year` 2021–2023 (`6,815` rows) and testing on 2024 (`3,379` rows). The selection rule chooses the simplest model within `0.02` days RMSE of the lowest GroupKFold RMSE.

### 3.3 Scenario Engine, Optimization, and Risk Scoring (Assumed Layer)
For product $p$, candidate factory $f$, current factory $c$, destination $d$, and ship mode $m$:
- **Estimated Order-to-Ship Days (Assumption A2):**
  $$\text{est\_days}(f) = \max\left(0,\; \text{baseline\_days}(m) + \frac{\text{dist}(f, d) - \text{dist}(c, d)}{\text{miles\_per\_day}}\right)$$
  At $f = c$, this reproduces the observed ship-mode baseline exactly (`0.0%` change).
- **Estimated Profit Change (USD):**
  $$\Delta\text{profit} = \text{units} \cdot r_{\text{freight}} \cdot (\text{dist}_c - \text{dist}_f) + \text{units} \cdot \text{unit\_cost} \cdot (\text{CI}_c - \text{CI}_f)$$
  where defaults are `miles_per_day = 500`, `freight_rate = $0.0001/unit-mile`, factory cost indices $\text{CI}_f = 1.0$, capacity cap $= 1.5\times$ current factory units, `min_support_lines = 30`, and `switching_cost_usd = $0` (shown separately, never netted into $\Delta\text{profit}$).
- **Multi-Criteria Ranking:** Feasible moves (`compatible division` and `proposed_units <= capacity_cap`) with positive lead-time or profit gains are min-max normalized into speed score $S$ and profit score $P$, ranked by $\text{score} = w \cdot S + (1 - w) \cdot P$. Under equal cost indices, shorter distance improves both speed and profit simultaneously, so $w$ primarily differentiates moves once plant cost indices differ.
- **Risk and Confidence:** Moves are flagged High Risk if $\Delta\text{profit} < 0$, `order_lines < 30`, capacity cap is exceeded, or profit sign / #1 factory rank flips across the speed (`300–800`) × positive freight-rate (`0.0001–0.0005`) grid. Every non-current move carries `capability_unverified` until business sign-off. Confidence equals $0.4 \cdot \min(1, \text{lines}/100) + 0.4 \cdot \text{stability} + 0.2 \cdot \text{feasibility}$, capped at **Medium** while A2 remains unvalidated.

### 3.4 Route Clustering
Each unique `factory × state × ship_mode` route (`506` routes) is summarized by `distance_mi`, `order_lines`, `units`, `residual_delay_days` (route mean minus ship-mode baseline), and `gross_margin_pct`, standardized via `StandardScaler`, and partitioned with K-means (`k = 2..6`) selected by silhouette score.

---

## 4. Results

### 4.1 Delay Model Evaluation (Measured)
| Model | GroupKFold MAE | GroupKFold RMSE | GroupKFold R² | 2024 Holdout MAE | 2024 Holdout RMSE | 2024 Holdout R² |
|---|---:|---:|---:|---:|---:|---:|
| **Ship-mode mean (Selected)** | **0.8035** | **0.9967** | **0.6734** | **0.8221** | **1.0071** | **0.6800** |
| Linear Regression | 0.8098 | 0.9988 | 0.6720 | 0.8270 | 1.0093 | 0.6786 |
| Random Forest | 0.8265 | 1.0159 | 0.6607 | 0.8420 | 1.0233 | 0.6696 |
| Gradient Boosting | 0.8112 | 0.9956 | 0.6741 | 0.8316 | 1.0095 | 0.6785 |

- **Raw Target Baseline:** Predicting un-corrected `raw_lead_days` from ship mode yields `R² = 0.0006`.
- **Feature Importance (Gradient Boosting on 2024 Holdout, RMSE increase on permutation):** `ship_mode` (`+1.27556` days) dominates, whereas `distance_mi` (`+0.00459`), `region` (`+0.00181`), `product_id` (`+0.00026`), and `current_factory_id` (`-0.00001`) carry virtually no signal.
- **Model Selection:** `ship_mode_mean` is selected because its RMSE (`0.9967`) is within `0.0011` days of Gradient Boosting (`0.9956`), well below the `0.02`-day threshold. Learned full-data ship-mode baselines are: `Same Day = 0.0439` days, `First Class = 2.1822` days, `Second Class = 3.2375` days, and `Standard Class = 4.9964` days.

![Distance vs Corrected Order-to-Ship Delay](figures/eda_distance_vs_delay_scatter.png)

### 4.2 Spatial Haul Patterns and Route Clustering (Measured)
Unit-weighted distances reveal strong cross-coastal mismatches:
- `Lot's O' Nuts` (AZ) averages `2,046.0` mi to the Atlantic region and `1,684.1` mi to the Gulf, versus `615.3` mi to Pacific states.
- `Wicked Choccy's` (GA) averages `2,126.0` mi to the Pacific region, versus `343.1` mi to the Gulf and `780.4` mi to Atlantic states.
- Highest unit-mile routes are `Wicked Choccy's -> California (Standard Class)` (`2,051` units × `2,193.7` mi = `4.50M` unit-miles) and `Lot's O' Nuts -> New York (Standard Class)` (`1,475` units × `2,144.0` mi = `3.16M` unit-miles).

![Unit-Weighted Distance by Factory and Region](figures/eda_distance_by_factory_region.png)

K-means clustering selects **$k = 2$** (`silhouette = 0.7241`, cross-seed Adjusted Rand Index `1.0`):
1. **Cluster 0 — Long-haul lower-volume routes:** `1,123` avg mi, `55` avg units, `-0.02` days vs. ship-mode baseline.
2. **Cluster 1 — High-volume long-haul routes:** `1,167` avg mi, `1,278` avg units (concentrated shipping volume over long routes; haul intensity rather than plant capacity).

### 4.3 Single-Factory Recommendations (Measured Distance + Estimated Time/Profit)
Under default placeholder assumptions (`500 mi/day`, `$0.0001/unit-mile`, `1.0` cost indices, division compatibility, `1.5×` capacity cap), **13 of 15 products (`97.75%` of units)** have at least one feasible alternative move. Each move below is evaluated **independently** (gains cannot be summed):

| Rank | Product | Move | Order Lines | Units | Measured Distance Δ | Est. Time Δ | Est. Profit Δ | Profit Stability | Confidence | Risk |
|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 1 | Wonka Bar -Scrumdiddlyumptious | `LON -> WCK` | 2,064 | 7,743 | `-10.07%` (`1,312.7 -> 1,180.5` mi) | `-4.42%` | `+$102.38` | 60.0% | 0.740 (Medium) | Medium |
| 2 | Wonka Bar - Nutty Crunch Surprise | `LON -> WCK` | 1,810 | 6,755 | `-9.96%` (`1,303.0 -> 1,173.2` mi) | `-3.92%` | `+$87.67` | 60.0% | 0.740 (Medium) | Medium |
| 3 | Laffy Taffy | `SGS -> OTH` | 10 | 27 | `-36.14%` (`1,271.4 -> 811.9` mi) | `-20.55%` | `+$1.24` | 75.0% | 0.440 (Low) | High (`low_support`) |
| 4 | Fun Dip | `SGS -> SEC` | 3 | 8 | `-43.86%` (`909.0 -> 510.3` mi) | `-19.37%` | `+$0.32` | 75.0% | 0.412 (Low) | High (`low_support`) |
| 5 | Wonka Bar - Fudge Mallows | `LON -> WCK` | 1,818 | 6,914 | `-8.83%` (`1,303.6 -> 1,188.5` mi) | `-3.09%` | `+$79.61` | 60.0% | 0.660 (Medium) | Medium |

Moving all three `LON` bars simultaneously to `WCK` would raise `WCK` load to `37,275` units, exceeding its `1.5×` capacity cap (`23,794.5` units). Meanwhile, moving `WCK`'s bars (`Milk Chocolate`, `Triple Dazzle Caramel`) to `LON` increases distance (`+8.89%`, `+5.81%`) and produces profit alerts (`-$87.82`, `-$53.27`).

### 4.4 Regional Dual-Sourcing (Measured Distance + Estimated Time/Profit)
Splitting production of each Wonka Bar across **both** chocolate plants (`LON + WCK`) and serving each customer state from the nearer plant cuts distances nearly in half:

| Product | Pair | Measured Distance (Now -> Dual) | Distance Δ | Est. Time Δ | Est. Profit Δ | Volume Split (`LON` / `WCK`) |
|---|---|---:|---:|---:|---:|---|
| Wonka Bar -Scrumdiddlyumptious | `LON + WCK` | `1,312.7 -> 655.3` mi | `-50.08%` | `-30.90%` | `+$509.08` | `44.1%` / `55.9%` |
| Wonka Bar - Fudge Mallows | `LON + WCK` | `1,303.6 -> 655.4` mi | `-49.72%` | `-29.78%` | `+$448.14` | `43.7%` / `56.3%` |
| Wonka Bar - Nutty Crunch Surprise | `LON + WCK` | `1,303.0 -> 652.4` mi | `-49.93%` | `-30.28%` | `+$439.49` | `42.4%` / `57.6%` |
| Wonka Bar - Milk Chocolate | `LON + WCK` | `1,195.0 -> 658.1` mi | `-44.93%` | `-24.40%` | `+$443.88` | `43.4%` / `56.6%` |
| Wonka Bar - Triple Dazzle Caramel | `LON + WCK` | `1,208.0 -> 647.5` mi | `-46.40%` | `-25.01%` | `+$425.77` | `44.9%` / `55.1%` |
| **Combined Chocolate Portfolio** | **`LON + WCK`** | **`1,261.8 -> 653.8` mi** | **`-48.19%`** | — | **`+$2,266.36`** | **`16,301` (`43.73%`) / `20,974` (`56.27%`)** |

Crucially, under combined `LON + WCK` dual-sourcing, `LON` volume falls from `21,412` to `16,301` units (`-23.9%`) and `WCK` rises from `15,863` to `20,974` units (`+32.2%`), remaining below `WCK`'s `1.5×` cap (`23,794.5` units).

---

## 5. Recommendations and Future Work

1. **Prioritize Dual-Sourcing Verification for Chocolate (`LON + WCK`):** Confirm whether Lot's O' Nuts and Wicked Choccy's can run all five Wonka Bar recipes without excessive line-changeover cost. That single operational confirmation unlocks a measured **48.19% distance reduction** across 96.43% of unit volume.
2. **Treat Single-Factory Chocolate Moves as Partial Alternatives Only:** If dual-sourcing is infeasible, shifting one `LON` bar (e.g., `CHO-SCR-58000` or `CHO-NUT-13000`) to `WCK` saves ~10% distance while respecting `1.5×` capacity. Do not relocate `WCK` bars to `LON`.
3. **Defer Sugar/Other Moves Pending Minimum Volume & Cost Validation:** Sugar/Other products represent only 3.57% of units and mostly fail the `min_support_lines = 30` threshold; `Kazookles` (`7.69%` margin) is especially exposed to small production-cost increases.
4. **Next-Phase Data Collection (Future Work):**
   - Confirm date offset **A1** and collect actual **customer delivery timestamps** to validate **A2**.
   - Replace placeholder defaults with contracted lane freight rates, per-plant manufacturing cost indices, physical line capacities, and switching costs.
   - Implement joint multi-product constrained optimization (`FR-12`) once real capacity and cost parameters are supplied.
