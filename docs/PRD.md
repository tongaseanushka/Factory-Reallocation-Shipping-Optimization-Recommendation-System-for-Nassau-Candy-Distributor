# Product Requirements Document
**Factory Reallocation & Shipping Optimization Recommendation System, Nassau Candy Distributor**

Status: Draft v1.0 · Date: 2026-12-25 · Related: `architecture.md`, `rules.md`, `phases.md`, `design.md`, `memory.md`

## 1. Summary
A decision-support tool that shows what happens if a product is made at a different factory: how far it would ship, how long it would likely take, what it would do to profit, and how much to trust that answer. Delivered as a Streamlit dashboard, a research paper and an executive summary.

## 2. Problem
Products are assigned to factories by static legacy rules. Nassau Candy cannot simulate a reassignment, quantify its impact before acting, or rank the options. Suspected effects are long shipping distances, high lead times in some regions, and lost margin.

## 3. What the data can and cannot support
Profiling of the 10,194 rows found four limits that shape this product. Details are in `memory.md`.

| Finding | Consequence |
|---|---|
| Raw `Ship Date − Order Date` is 904–1,642 days | The column cannot be used as is. A date correction is needed and must be confirmed by the data owner |
| After correction, ship mode explains about 67% of delay variation. Adding product, factory, region and distance adds nothing | **The data cannot show that changing factory changes lead time** |
| No freight cost, capacity or plant capability fields | Profit and feasibility rest on inputs the business must supply |
| Chocolate is 96.5% of rows; 7 products have 10 rows or fewer | Recommendations for small products are low confidence |

**Product stance:** distances are calculated from coordinates, the ship-mode delay is learned from data, and the effect of distance on delay is a stated, adjustable assumption. The UI must never present the third as a model prediction.

## 4. Goals and non-goals
**Goals**
1. Compare any product across all five factories.
2. Rank feasible reassignments by a speed-versus-profit priority.
3. Show the assumptions behind every estimate, and how results change when they change.
4. Flag risky or weakly supported recommendations.

**Non-goals (v1)**
- Changing orders, production schedules or any live system.
- Demand forecasting, inventory or carrier selection.
- Road-network routing. Straight-line (great-circle) distance is used.

## 5. Users
| User | Needs |
|---|---|
| Operations / supply chain planner | Explore scenarios by product, region and ship mode |
| Leadership | A short ranked list with impact and risk |
| Finance | Profit effect and the cost assumptions behind it |
| Government stakeholders (per brief) | Plain-language executive summary |

## 6. Functional requirements
P0 = required for release, P1 = should have, P2 = later.

| ID | Requirement | Priority | Accepted when |
|---|---|---|---|
| FR-01 | Load, validate and clean the CSV | P0 | Row count, totals and the date rule pass automated tests |
| FR-02 | Predict ship-mode delay; compare Linear Regression, Random Forest, Gradient Boosting | P0 | RMSE, MAE and R² reported for all three plus a ship-mode-mean baseline |
| FR-03 | **Factory Optimization Simulator:** select a product and see distance, estimated lead time and profit effect for each factory | P0 | All 5 factories shown; infeasible ones marked with the reason |
| FR-04 | **What-If Analysis:** current versus proposed assignment | P0 | Change shown overall, by region and by ship mode |
| FR-05 | **Recommendation Dashboard:** top-N ranked reassignments | P0 | Ranking responds to the priority slider and filters; can be exported as CSV |
| FR-06 | **Risk & Impact Panel:** profit alerts and high-risk warnings | P0 | Every flag states its reason |
| FR-07 | Controls: product, region, ship mode, priority slider | P0 | Apply consistently on every screen |
| FR-08 | Assumption editor: transit speed, freight rate, factory cost index, capacity cap, compatibility, switching cost | P0 | Changes recalculate results; "reset to defaults" works |
| FR-09 | Regional dual-sourcing scenario: one product made at two factories, each serving its nearer customers | P1 | Volume split per factory is shown |
| FR-10 | Route and product clustering: slow routes and high-volume long-haul region–product pairs | P1 | Clusters have plain-language labels |
| FR-11 | Sensitivity view across the assumption ranges | P1 | Shows whether the top recommendation holds |
| FR-12 | Multi-product plan optimised jointly under capacity | P2 | |

## 7. KPIs
| KPI | Definition |
|---|---|
| Distance Reduction % | Unit-weighted `(current − proposed) / current` distance. The most reliable operational measure |
| Lead Time Reduction % | Same ratio on estimated days. Assumption-based; not reported for Same Day, whose baseline is near zero |
| Profit Impact Stability | Share of tested assumption combinations where the profit change is zero or positive |
| Scenario Confidence Score | 0–1 from data support, ranking stability and verified feasibility (formula in `architecture.md`). Capped at Medium until transit time is validated |
| Recommendation Coverage | Share of products, and of units, with at least one feasible alternative evaluated |

## 8. Non-functional requirements
- Any control change updates the screen in under 3 seconds.
- The same data and configuration give the same results (fixed random seeds).
- No customer ID, city or postal code appears in the UI or exports.
- Assumptions live in one config file, not in code.
- Runs locally with one command; deployable to a hosted Streamlit service.

## 9. Deliverables
1. Streamlit dashboard.
2. Research paper: EDA, data limitations, method, insights, recommendations.
3. Executive summary for government stakeholders.
4. Source code, tests and these documents.

## 10. Success criteria
- Delay model MAE ≤ 0.85 days and R² ≥ 0.65 on grouped cross-validation (current measurement: 0.80 and 0.67).
- Every recommendation shows distance change, estimated time change, profit change, confidence and risk flags.
- A new user can go from opening the app to reading a top recommendation without instructions.
- The paper and UI state clearly which results are measured and which are assumed.

## 11. Risks
| Risk | Mitigation |
|---|---|
| Date correction is wrong | Confirm with data owner; if rejected, drop lead-time claims and ship a distance-only tool |
| Transit assumption read as fact | "Estimated" labels, assumption strip on every screen, sensitivity view |
| Optimiser sends nearly everything to one factory | Capacity cap and compatibility rules on by default |
| Proposed plant cannot make the product | Marked "unverified"; needs sign-off |
| Over-reading small products | Low-support flag |

## 12. Open questions for Nassau Candy
1. Why are ship dates years after order dates, and is the correction in `memory.md` right?
2. Can Lot's O' Nuts and Wicked Choccy's each make all five Wonka Bars?
3. Can chocolate be made at any of the other three factories?
4. What are the real freight rates, factory production costs, capacities and switching costs?
5. Are there actual delivery dates? Ship date measures dispatch, not arrival.
6. Who are the government stakeholders and what do they need to decide?

Question 5 matters most for the core method: a delay measured up to dispatch would not be expected to depend on distance, which may be why none appears.
