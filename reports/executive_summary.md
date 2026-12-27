# Executive Summary: Nassau Candy Factory Reallocation & Shipping Optimization

**Date:** 2026-12-25 · **Audience:** Executive Leadership & Government Stakeholders

---

## Bottom Line

Nassau Candy ships **38,654 candy units** (`$141,783.63` in sales, `$93,442.80` gross profit) an average of **1,249 miles** per unit across North America because products are locked to single legacy factories—for example, Georgia ships `2,194` miles to California while Arizona ships `2,144` miles to New York.

Our analysis shows that **dual-sourcing the five Wonka chocolate bars (`96.4%` of company volume) between the Arizona (`Lot's O' Nuts`) and Georgia (`Wicked Choccy's`) plants cuts measured chocolate shipping distance by `48.2%` (`1,262` to `654` miles)**—provided both plants can produce all five recipes. Single-factory moves yield smaller gains (`8.8%–10.1%` distance reduction for individual `Lot's O' Nuts` bars moved to Georgia) and cannot all be stacked together without exceeding assumed plant capacity.

---

## What Is Measured vs. What Is Estimated

To prevent over-claiming from incomplete operational records, every metric in our dashboard and reports separates measured facts from assumption-driven estimates:

| Category | Status | What It Tells Us |
|---|---|---|
| **Shipping distances & order volumes** | **Measured** | Calculated directly from factory and state/province coordinates across 10,194 order lines (59 U.S./Canadian destinations). |
| **Order-to-ship dispatch pattern** | **Measured (with date fix A1)** | Historical dispatch timing depends almost entirely on ship mode (`Same Day` `0.0` days to `Standard Class` `5.0` days). Distance and factory choice show no effect on historical warehouse dispatch speed. |
| **Estimated transit-time & profit changes** | **Estimated (Assumptions)** | Because delivery dates, freight rates, plant cost differences, capacities, and plant capabilities are not in the order file, all time and profit gains are **Estimates** calculated from editable assumptions in the dashboard. |

---

## Key Recommendations

1. **Evaluate Dual-Sourcing Across Both Chocolate Plants (`LON + WCK`) First:**
   - Assigning each customer order for the five Wonka Bars to the nearer of Arizona (`43.7%` of units) or Georgia (`56.3%` of units) cuts average shipping distance from **`1,262` miles to `654` miles (`-48.2%`)**.
   - Under placeholder assumptions (`500 mi/day`, `$0.0001/unit-mile`, equal plant costs), this generates an **Estimated** `24%–31%` transit-time reduction per bar and **Estimated `+$2,266`** in combined freight savings while keeping both factories within a `1.5×` unit capacity ceiling.
   - **Action needed:** Plant engineering must verify whether both facilities can produce all five chocolate bars and confirm changeover costs.
2. **Use Single-Factory Reassignments Selectively:**
   - Moving one Arizona chocolate bar (`Scrumdiddlyumptious`, `Nutty Crunch Surprise`, or `Fudge Mallows`) to Georgia reduces its shipping distance by **`8.8%–10.1%`** (`+$80` to `+$102` Est. profit). Moving Georgia bars to Arizona *increases* distance and reduces profit.
   - Recommendations are evaluated individually and **do not add up**.
3. **Avoid Acting on Low-Volume Sugar/Other Lines Without Cost Data:**
   - Seven Sugar/Other products have `10` order lines or fewer (`< 30` minimum support) and are flagged High Risk (`low_support`). Any operational move on small lines—or low-margin products such as `Kazookles` (`7.7%` gross margin)—requires verified plant costs first.

---

## Six Decisions Needed From Nassau Candy to Finalize Operations Plan

1. **Date encoding (A1):** Confirm why raw ship dates fall 904–1,642 days after order dates and verify the correction rule.
2. **Chocolate cross-capability:** Confirm whether `Lot's O' Nuts` and `Wicked Choccy's` can each manufacture all five Wonka Bars.
3. **Midwest chocolate capability:** Confirm whether `Secret Factory` (IL), `The Other Factory` (TN), or `Sugar Shack` (MN) can produce chocolate.
4. **Actual cost & capacity inputs:** Supply real lane freight rates, factory unit production costs, capacity ceilings, and one-time switching costs.
5. **Customer delivery timestamps:** Provide actual arrival dates (`Ship Date` currently tracks dispatch only) to validate transit-speed assumptions.
6. **Stakeholder policy scope:** Clarify which public-sector or regional economic priorities (e.g., local employment, emissions/haul reduction, regional supply resilience) govern factory reallocations.
