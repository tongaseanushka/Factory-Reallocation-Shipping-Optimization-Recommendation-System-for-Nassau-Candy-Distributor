# Design
UI and UX for the Streamlit dashboard. Related: `PRD.md` (requirements), `architecture.md` (data returned by the engine).

## 1. Principles
1. **Answer first.** Each screen opens with its conclusion in one sentence, then the evidence.
2. **Measured and estimated look different.** A planner should never confuse the two.
3. **The map is the centrepiece.** Reallocation is about where things travel. Everything else stays quiet.
4. **Risk sits next to the benefit**, not on a separate page only.

## 2. Visual system
| Token | Hex | Use |
|---|---|---|
| `ink` | `#2E1F1B` | Text (cocoa) |
| `paper` | `#FFFFFF` | Background |
| `shelf` | `#F3F4F6` | Sidebar, panels |
| `current` | `#7A7F87` | Current assignment |
| `proposed` | `#5B2A86` | Proposed assignment, primary actions (wrapper purple) |
| `gain` | `#0F766E` | Improvement |
| `caution` | `#B45309` | Medium risk, estimates |
| `alert` | `#B42318` | High risk, profit loss |

- **Type:** Streamlit's default sans-serif. Page title 28 px, section 20 px, body 16 px, caption 13 px. Tabular figures in tables.
- **Theme:** light, set in `.streamlit/config.toml`.
- **Measured vs estimated:** measured values are plain with solid lines. Estimated values carry the word "Est." and use dashed lines.
- Colour never carries meaning alone: pair it with a word, sign or icon.

## 3. Layout
Persistent sidebar, four pages, and an assumption strip under every title.

```
┌──────────────┬────────────────────────────────────────────┐
│ Product   ▾  │ Page title                                 │
│ Region    ▾  │ Assumed: 500 mi/day, $0.0001/unit-mile [edit]│
│ Ship mode ▾  │                                            │
│              │ One-sentence answer                        │
│ Priority     │                                            │
│ Profit ─●─ Speed │ KPI row                                 │
│              │ Main view                                  │
│ Assumptions ▸│ Detail table                               │
└──────────────┴────────────────────────────────────────────┘
```

## 4. Screens
### Home
Short statement of what the tool does, the top three recommendations, and a "What the data can't tell us" panel.

### Factory Optimization Simulator
```
"Secret Factory is closest for Fudge Mallows. Capability not verified."
[ Map: factory points + lines to customer states, width = units ]
Factory | Feasible | Distance (mi) | Est. days | Profit change | Confidence | Flags
```
Infeasible factories stay in the table, greyed, with the reason.

### What-If Scenario Analysis
Choose product and proposed factory (or dual-sourcing pair).
```
[ Current: grey ]          [ Proposed: purple ]
Distance ▏Est. days ▏Profit change
[ Grouped bars by region ]   [ By ship mode ]
[ Sensitivity: does the gain hold across speeds and rates? ]
```

### Recommendation Dashboard
```
# | Product | Move | Distance Δ | Est. time Δ | Profit Δ | Confidence | Risk
```
Numbering is real rank. Selecting a row opens it in What-If. A "Download CSV" button includes the assumptions used. Note above the table: "Each move is evaluated on its own. Gains do not add up."

### Risk & Impact Panel
Profit alerts first, then high-risk moves grouped by reason, then capacity use per factory (current vs proposed units).

## 5. Controls
| Control | Behaviour |
|---|---|
| Product | Single select; "All products" on Recommendations and Risk |
| Region | Multi-select, default all |
| Ship mode | Multi-select, default all |
| Priority slider | 0 = profit, 1 = speed, default 0.5. When cost indices are equal, show: "Speed and profit agree under these assumptions, so this has little effect." |
| Assumptions | Collapsed expander with reset button |

## 6. States
| State | Message |
|---|---|
| No rows match | "No orders match these filters. Widen the region or ship mode." |
| Low support | "Only {n} order lines. Treat as indicative." |
| Same Day only | "Same Day orders already leave within a day, so time change isn't shown." |
| No beneficial move | "No feasible move beats the current assignment under these settings." |
| Missing model | "Delay model not found. Run the training command, then reload." |

## 7. Wording
Sentence case, plain verbs. Use "factory", "move", "estimated days to ship", "profit change". Avoid "residual", "R²" and "feature" on screens; those belong in the paper. Currency in USD, distance in miles, days to one decimal.

## 8. Accessibility
Text contrast at least 4.5:1, full keyboard use, a table equivalent for every chart and map, readable at laptop width with columns stacking on narrow screens.
