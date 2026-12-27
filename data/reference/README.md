# Reference Table Sources

- **factories.csv**: Facility coordinates and identifiers from `docs/memory.md` (`LON`, `WCK`, `SGS`, `SEC`, `OTH`).
- **products.csv**: Product-to-factory assignments from `docs/memory.md`, joined by `Product ID` with `Division` taken from `Nassau_Candy_Distributor.csv` per `docs/rules.md` (`OTH-FIZ-56000` is `Sugar`).
- **state_centroids.csv** (59 rows):
  - **United States (48 contiguous states + District of Columbia):** Google Public Data / Dataset Publishing Language canonical `states.csv` centroid coordinates.
  - **Canada (10 provinces):** Standard GeoNames provincial geographic centroid coordinates (decimal degrees).
