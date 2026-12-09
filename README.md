# Bangkok Traffic Pulse

How does Bangkok's traffic rise and fall through the day, which roads behave
alike, and does traffic or rain change PM2.5? Vehicles in 61,319 images from
100 BMA CCTV cameras (25-31 Aug 2026) are counted with YOLO, cleaned in a
DuckLake lakehouse (bronze -> silver -> gold), joined with PM2.5 (OpenAQ) and
weather (Open-Meteo), and shown in a Streamlit dashboard with an animated map.

**Live dashboard: https://bangkok-traffic-pulse-kpfcm7o3prpwvtratx5uf4.streamlit.app/**

## Project structure
- `data/raw/` images zip and camera list (not in Git)
- `data/lake/` DuckLake catalog and Parquet files (not in Git)
- `src/collect/` API scrapers, bronze
- `src/process/` YOLO counting, silver, gold
- `src/analysis/` statistics and models
- `notebooks/` exploration
- `dashboard/` dashboard app

## Data sources (all free, no API key)

| Source | What | How |
|---|---|---|
| Class dataset (2110403 DSDE) | 61,319 CCTV images + camera list | files in `data/raw/` |
| [OpenAQ archive](https://openaq.org) (AWS S3, public) | PM2.5 of 24 stations | `src/collect/scrape_openaq.py` |
| [Open-Meteo archive](https://open-meteo.com) | hourly weather per camera and station | `src/collect/scrape_weather.py` |


## Setup

Create and activate a Python 3.12 environment, then

```bash
pip install -r requirements.txt

Put the class files in `data/raw/` (data/ is not in git):

    data/raw/cctv_images.zip
    data/raw/cctv_info.csv```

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
    10 predict_traffic        gold.prediction_scores, gold.rain_effect*
    11 pm25_traffic           gold.pm25_traffic_tests
    12 export_snapshot        dashboard/snapshot/*.parquet (for the online dashboard)

Every step can be rerun safely (same result, no duplicates).
Steps 3-5 download again on every run; skip them if nothing changed.

## Dashboard

```bash
streamlit run dashboard/app.py
```

## Project structure

    config.py              every setting and threshold, with the reason
    src/
      lake.py              connect to the DuckLake lake
      geo.py               distances, nearest point
      pipeline.py          runs all steps in order
      collect/             raw data -> bronze
      process/             YOLO counts, bronze -> silver -> gold
      analysis/            maps, KMeans, prediction, PM2.5 tests -> gold
    dashboard/             Streamlit app (one file per tab in tabs/)
    notebooks/             exploration, in order 01 -> 07
    data/                  raw files and the lake (not in git)