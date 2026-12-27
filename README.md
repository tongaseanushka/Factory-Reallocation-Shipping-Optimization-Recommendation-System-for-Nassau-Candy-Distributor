# Nassau Candy Distributor — Factory Reallocation & Shipping Optimization

Decision-support system for evaluating product-to-factory reallocations across Nassau Candy's five facilities, balancing great-circle shipping distance, estimated order-to-ship transit impact, and profit impact under transparent, configurable assumptions.

## Project Documentation

See `docs/` for the full specification:
- [PRD.md](docs/PRD.md) — Problem statement, requirements, KPIs, and open questions
- [architecture.md](docs/architecture.md) — System design, data layer, modeling, and engine formulas
- [design.md](docs/design.md) — Streamlit UI/UX specification
- [phases.md](docs/phases.md) — Phased delivery roadmap and exit criteria
- [rules.md](docs/rules.md) — Honesty, data, modeling, code, and testing constraints
- [memory.md](docs/memory.md) — Verified data facts, decision log, and current status

## Setup & Commands (once later phases are implemented)

```bash
pip install -r requirements.txt
pip install -e .
pytest
python -m nassau.models.train
streamlit run app/Home.py
```

Raw data in `data/raw/Nassau_Candy_Distributor.csv` and row-level `data/processed/orders.parquet` are excluded from version control and must never be committed or published. Public deployments use the aggregated, customer-free file `data/processed/orders_agg.parquet`.
