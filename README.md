# Bangkok traffic vs PM 2.5

Does heavy traffic (especially trucks and buses) make air worse near Bangkok roads?

Vehicles are counted in Bangkok CCTV images and joined with PM2.5, weather,
and road data from free public APIs. Data is stored in a DuckLake lakehouse
using medallion architecture (bronze, silver, gold).

## Project structure
- `data/raw/` images zip and camera list (not in Git)
- `data/lake/` DuckLake catalog and Parquet files (not in Git)
- `src/collect/` API scrapers, bronze
- `src/process/` YOLO counting, silver, gold
- `src/analysis/` statistics and models
- `notebooks/` exploration
- `dashboard/` dashboard app

## Data

### Class dataset (manual download)

Download both files from the course (2110403 DSDE) Google Drive into
`data/raw/`.


## Setup

Create and activate a Python 3.12 environment, then

```bash
pip install -r requirements.txt
```

## Run everything (pipeline)

```bash
python -m src.pipeline
```

Builds the whole lake from the raw files: bronze -> silver -> gold

Order of the steps:

    1 load_cameras            bronze.cameras
    2 index_images            bronze.cctv_images
    3 check_openaq_locations  bronze.openaq_locations   (internet)
    4 scrape_openaq           bronze.openaq_measurements (internet)
    5 scrape_weather          bronze.weather_hourly     (internet; needs 1, 3)
    6 count_vehicles          bronze.vehicle_counts     (slow; resumes)
    7 build_silver            silver.*
    8 build_gold              gold.*
    9 cluster_cameras         gold.camera_cluster       (KMeans road personalities)
   10 predict_traffic         gold.prediction_scores, gold.rain_effect*
   11 pm25_traffic            gold.pm25_traffic_tests

Every step can be rerun safely (same result, no duplicates).
Steps 3-5 download again on every run; skip them if nothing changed.

## Dashboard

```bash
streamlit run dashboard/app.py
```