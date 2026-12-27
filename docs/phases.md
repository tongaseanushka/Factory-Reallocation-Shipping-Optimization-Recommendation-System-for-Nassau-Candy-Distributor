# Build Phases
Each phase ends with exit criteria. Do not start the next phase until they are met. Update `memory.md` when a phase closes.

```
0 Confirm → 1 Data → 2 EDA → 3 Model → 4 Engine → 5 Optimiser → 6 Clustering → 7 Dashboard → 8 Reports
```

## Phase 0: Confirm assumptions and set up
- [x] Send the open questions (`PRD.md` section 12) to the data owner or mentor (presented to user; no owner answers available yet, proceeding on labelled-assumptions basis per Exit criteria)
- [x] Record the decision on date correction (A1) and transit assumption (A2)
- [x] Create the repository layout, `requirements.txt`, `.gitignore` (raw data excluded)

**Exit:** A1 and A2 are confirmed, or explicitly accepted as labelled assumptions. If no answer arrives, proceed on the second basis.
**If A1 is rejected:** skip Phase 3, remove lead-time KPIs, build a distance and margin tool.

## Phase 1: Data pipeline
- [x] Loader, validation, cleaning, date correction
- [x] Factory, product and state centroid reference tables
- [x] Distance feature; write `orders.parquet`
- [x] Tests reproducing the facts in `memory.md`

**Exit:** 10,194 rows preserved, totals match, 10,190 rows fall in 0–7 days, every state matched.

## Phase 2: Exploratory analysis
- [x] Volume, sales and margin by product, region, ship mode, factory
- [x] Delay before and after correction
- [x] Factory-to-customer distance by route
- [x] Data limitations section

**Exit:** `notebooks/eda.ipynb` runs top to bottom; key charts saved for the paper.

## Phase 3: Predictive modelling
- [x] Baseline, Linear Regression, Random Forest, Gradient Boosting
- [x] Grouped cross-validation and time holdout
- [x] Feature importance showing what does and does not carry signal
- [x] Save model and `metrics.json`

**Exit:** MAE ≤ 0.85, R² ≥ 0.65; selection rationale written.

## Phase 4: Scenario engine
- [x] Time and profit formulas, `assumptions.yaml`
- [x] `simulate()` for all five factories
- [x] Sensitivity grid

**Exit:** current assignment shows exactly zero change; hand-checked example for one product matches; tests pass.

## Phase 5: Optimisation, risk and recommendations
- [x] Compatibility and capacity filters
- [x] Priority score, ranking, risk flags, confidence
- [x] Regional dual-sourcing scenario (P1)
- [x] KPI calculations

**Exit:** ranking responds to the slider when cost indices differ; no infeasible move is recommended.

## Phase 6: Clustering
- [x] Route features, K-means, silhouette selection
- [x] Plain-language cluster names; slow and high-volume long-haul lists

**Exit:** clusters are stable across seeds and each can be described in one sentence.

## Phase 7: Streamlit dashboard
- [x] Shared filters and assumption strip
- [x] Simulator, What-If, Recommendations, Risk & Impact screens per `design.md`
- [x] CSV export, empty and error states
- [x] Performance and keyboard check; deploy

**Exit:** FR-01 to FR-08 accepted; each update under 3 seconds; no customer fields visible.

## Phase 8: Research paper and executive summary
- [x] Paper: context, data, limitations, method, results, recommendations, future work
- [x] Executive summary in plain language, 1–2 pages
- [x] Check every number against current code output

**Exit:** both documents separate measured results from assumed ones.

## Later
Real freight and capacity data, delivery dates, road distances, joint multi-product optimisation (FR-12).
