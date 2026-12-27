# Project Memory
Living context. Read at the start of each session and update at the end. Newest decisions go at the top of the log.

## Current status
- **Date:** 2026-12-25
- **Phase:** 8 complete (v1.0). All Phases 0–8 built, verified against code output, and tested.
- **Next:** obtain data-owner answers to the 6 open questions below, validate A1/A2, and plan Phase 2/v2 enhancements (real freight/capacity tables, delivery dates, joint optimization FR-12).

## Project in one line
Recommend which Nassau Candy products to move between five factories, balancing shipping efficiency and profit, via a Streamlit dashboard.

## Verified data facts
From exploratory profiling of `Nassau_Candy_Distributor.csv`. Phase 1 tests must reproduce them.

- 10,194 rows, 18 columns, 8,549 orders, 15 products; no missing values or duplicate rows
- Order dates 2024-01-02 to 2025-12-31; ship dates 2026-06-30 to 2030-06-28 (`DD-MM-YYYY`)
- Sales $141,783.63 · gross profit $93,442.80 · units 38,654 · `Sales − Cost = Gross Profit` holds
- US 9,994 rows, Canada 200; 59 states/provinces; regions Pacific, Atlantic, Interior, Gulf
- Ship modes: Standard 6,120 · Second 1,979 · First 1,548 · Same Day 547
- Divisions (rows): Chocolate 9,844 · Other 310 · Sugar 40
- Unit price and unit cost are constant for each product

### Date problem and correction (A1, unconfirmed)
Raw delay is 904–1,642 days. `Order ID` carries years 2021–2024 while `Order Date` says 2024–2025.

`lead_days = (ship_date − 2000 days) − (order_date − (order_date.year − order_id_year) years)`

10,190 rows land in 0–7 days; the other 4 are 8 or 11. The offset was found by fitting the data, so it is an inference. The per-mode pattern supports it:

| Ship mode | Mean | Range |
|---|---|---|
| Same Day | 0.04 | 0–1 |
| First Class | 2.18 | 1–4 |
| Second Class | 3.24 | 1–5 |
| Standard Class | 5.00 | 3–11 |

### Signal
- Grouped 5-fold CV on corrected delay: ship mode only gives MAE 0.80, RMSE 1.00, R² 0.67 (all three model types)
- Adding product, factory, region and distance: R² stays about 0.67 (0.669 to 0.674), no real gain
- Distance vs delay correlation: 0.006
- State averages differ slightly within ship mode, not in line with distance; not used
- Raw delay as target: R² at or below 0

### Distance (preliminary)
Great-circle miles, unit-weighted, using approximate state centroids typed in for profiling. Recompute with a sourced centroid table.

- Current assignment, all products (`state_centroids.csv`): `1,249.03` mi unit-weighted (chocolate `1,261.82` mi); preliminary profiling estimate was `~1,235` mi (`~1,248` mi chocolate).
  - Fudge Mallows (`LON`): `1,303.6` mi now, `928.5` mi at `SEC`
  - Nutty Crunch Surprise (`LON`): `1,303.0` mi now, `911.3` mi at `SEC`
  - Scrumdiddlyumptious (`LON`): `1,312.7` mi now, `932.0` mi at `SEC`
  - Milk Chocolate (`WCK`): `1,195.0` mi now, `934.5` mi at `SEC`
  - Triple Dazzle Caramel (`WCK`): `1,208.0` mi now, `935.0` mi at `SEC`

- Moving the three Lot's O' Nuts bars to Wicked Choccy's cuts their distance about 9–10%
- **Largest lead found:** make all five bars at both chocolate plants and ship from the nearer one: 1,248 → 644 mi (−48%), split about 44% Lot's / 56% Wicked by units. Needs capability and capacity confirmation
- Without constraints, per-product best moves send 99.9% of units to Secret Factory

## Factories
| ID | Name | Lat | Lon |
|---|---|---|---|
| LON | Lot's O' Nuts | 32.881893 | −111.768036 |
| WCK | Wicked Choccy's | 32.076176 | −81.088371 |
| SGS | Sugar Shack | 48.11914 | −96.18115 |
| SEC | Secret Factory | 41.446333 | −90.565487 |
| OTH | The Other Factory | 35.1175 | −89.971107 |

## Current assignments
| Factory | Products (ID) |
|---|---|
| LON | Nutty Crunch Surprise (CHO-NUT-13000), Fudge Mallows (CHO-FUD-51000), Scrumdiddlyumptious (CHO-SCR-58000) |
| WCK | Milk Chocolate (CHO-MIL-31000), Triple Dazzle Caramel (CHO-TRI-54000) |
| SGS | Laffy Taffy (SUG-LAF-25000), SweeTARTS (SUG-SWE-91000), Nerds (SUG-NER-92000), Fun Dip (SUG-FUN-75000), Fizzy Lifting Drinks (OTH-FIZ-56000) |
| SEC | Everlasting Gobstopper (SUG-EVE-47000), Lickable Wallpaper (OTH-LIC-15000), Wonka Gum (OTH-GUM-21000) |
| OTH | Hair Toffee (SUG-HAI-55000), Kazookles (OTH-KAZ-38000) |

## Gotchas
- `Wonka Bar -Scrumdiddlyumptious` has no space after the hyphen: join on ID
- Fizzy Lifting Drinks is **Sugar** in the CSV but **Other** in the brief; use the CSV (meaning `SGS` currently makes only `Sugar` products)
- `Order ID` embeds `<Country>-<Year>-<OrderNum>-<ProductID>` (8,549 unique `Order ID`s across 5,111 base `<Country>-<Year>-<OrderNum>` orders); all lines sharing a base order share the same dates/ship mode/state
- 449 postal codes are 4 characters (lost leading zero); 200 Canadian codes are 3 characters
- Ship date is dispatch, not delivery

## Decision log
| Date | Decision | Reason | Status |
|---|---|---|---|
| 2026-12-27 | Ship aggregated `data/processed/orders_agg.parquet` for public repo/deployment and exclude row-level `orders.parquet` from git | `architecture.md` §11 & `rules.md` §3: `order_id` encodes customer number segment; aggregated parquet produces identical scenario, optimizer, and cluster outputs with zero customer/order keys | Accepted |
| 2026-12-25 | Use `matplotlib==3.11.1` in `notebooks/eda.ipynb` for static PNG figure export | Plotly static PNG export requires `kaleido` (not installed); runtime dashboard still uses Plotly only | Accepted |
| 2026-12-25 | Accept A1 (date correction) and A2 (transit-speed assumption) as labelled assumptions; use placeholder defaults in `config/assumptions.yaml` | Phase 0 exit rule: user instructed to proceed properly without business-owner answers yet; all estimates must be labelled **Estimated** and capability flagged unverified | Accepted (labelled assumption) |
| 2026-12-25 | Add `pyarrow==25.0.1` to `requirements.txt` | Required by pandas for `orders.parquet` and `clusters.parquet` I/O | Accepted |
|---|---|---|---|
| 2026-12-25 | Three-part estimate: measured distance, learned ship-mode delay, assumed transit effect | Data has no factory or distance signal | Proposed |
| 2026-12-25 | Apply date correction A1 | Raw delay unusable | Needs confirmation |
| 2026-12-25 | Compatibility defaults to factories already making the division | Plant capability unknown | Proposed |
| 2026-12-25 | Capacity cap 1.5× current units | Stops one factory absorbing everything | Placeholder |
| 2026-12-25 | Great-circle distance from state centroids | No road or address data in scope | Proposed |

## Open questions
| # | Question | Answer |
|---|---|---|
| 1 | Why are ship dates years late, and is A1 right? | |
| 2 | Can both chocolate plants make all five bars? | |
| 3 | Can other factories make chocolate? | |
| 4 | Real freight rates, production costs, capacities, switching costs? | |
| 5 | Are delivery dates available? | |
| 6 | Who are the government stakeholders? | |
