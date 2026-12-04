# Bangkok traffic vs PM 2.5

Does heavy traffic (especially trucks and buses) make air worse near Bangkok roads?

Vehicles are counted in Bangkok CCTV images and joined with PM2.5, weather,
and road data from free public APIs. Data is stored in a DuckLake lakehouse
using medallion architecture (bronze, silver, gold).

## Project structure
- `data/images/` CCTV images (not in Git)
- `data/lake/` DuckLake catalog and Parquet files (not in Git)
- `src/collect/` API scrapers, bronze
- `src/process/` YOLO counting, silver, gold
- `src/analysis/` statistics and models
- `notebooks/` exploration
- `dashboard/` dashboard app

## Setup

Create and activate a Python 3.12 environment, then

```bash
pip install -r requirements.txt
```

Run all commands from the project root folder.

Create the data lake:
```bash
python -m src.lake
```