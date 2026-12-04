# bangkok-traffic-pm25

Does heavy traffic (especially trucks and buses) make air worse near Bangkok roads?

## Project structure
- `data/images/` CCTV images (not in Git)
- `data/lake/` DuckLake catalog and Parquet files (not in Git)
- `src/collect/` API scrapers, bronze
- `src/process/` YOLO counting, silver, gold
- `src/analysis/` statistics and models
- `notebooks/` exploration
- `dashboard/` dashboard app