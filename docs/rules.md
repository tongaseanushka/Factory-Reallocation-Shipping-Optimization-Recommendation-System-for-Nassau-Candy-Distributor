# Project Rules
For anyone, human or AI assistant, working on this codebase. If a rule conflicts with a request, say so and ask before breaking it.

## 1. Start of every session
1. Read `memory.md`, then the current phase in `phases.md`.
2. Consult `PRD.md`, `architecture.md` and `design.md` for the area you are changing.
3. Work only on the current phase unless asked otherwise.

## 2. Honesty rules (never break)
1. Never present an assumption as a prediction. Anything that depends on transit speed, freight rate or cost index is labelled **Estimated**.
2. Never claim the data shows that factory or distance affects lead time. It does not.
3. Never use `raw_lead_days` as a model target or show it as delivery time.
4. Never tune, filter or resample data to create a factory or distance effect.
5. Never report a metric that the current code did not produce.
6. Call the target "order-to-ship delay" in technical text. It is not delivery time.

## 3. Data rules
- Never edit files in `data/raw/`.
- Never drop rows silently. Flag them and log the count.
- Do not remove rows as outliers just for high sales or units; large orders are real.
- Join on `Product ID`. Take division from the CSV, not the brief.
- Parse dates with the explicit format `%d-%m-%Y`.
- Keep customer ID, city and postal code out of the UI, exports, logs and any public repository.

## 4. Modelling rules
- Always compare against the ship-mode-mean baseline.
- Split by `Order ID`; rows of one order never cross folds.
- No leakage: `ship_date`, `raw_lead_days` and anything derived from them are never features.
- Seed every random step (`random_state=42`).
- Prefer the simpler model when performance is equal.

## 5. Recommendation rules
- Show no recommendation without confidence, risk flags and the assumptions used.
- Infeasible options are visible and explained, not hidden.
- Unverified plant capability is always flagged.
- Do not add savings from separate moves together; they are not evaluated jointly.

## 6. Code rules
- `src/` does not import Streamlit. Pages contain layout and calls, not business logic.
- Type hints and short docstrings on public functions.
- No magic numbers: tunables go in `config/assumptions.yaml`.
- Paths are relative to the project root.
- No new dependency without a note in the `memory.md` decision log.
- No secrets in the repository.

## 7. Testing rules
- Every engine function has a test, including an edge case.
- A change to the date rule, distance, time or profit formulas needs an updated test.
- Run `pytest` before marking work done. Do not delete or weaken a failing test to make it pass.

## 8. Assistant working rules
- Make small, focused changes and state what changed.
- Ask before changing a formula, a default assumption, the folder structure or the scope.
- Do not invent business facts such as capacities, costs or plant capabilities. Add an open question instead.
- If the data contradicts these documents, stop and report it.

## 9. Git
Branches `phase-N/short-name`; commits `type: summary` (`feat`, `fix`, `data`, `docs`, `test`).

## 10. Definition of done
Meets the acceptance criteria · tests pass · labels follow section 2 · docs updated if behaviour changed · `memory.md` updated.
