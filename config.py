"""Project settings."""
from pathlib import Path

LAKE_DIR = Path("data/lake")
LAKE_CATALOG = LAKE_DIR / "catalog.ducklake"
LAKE_DATA_PATH = LAKE_DIR / "files"

LAYERS = ("bronze", "silver", "gold")

# Class dataset (see README)
RAW_DIR = Path("data/raw")
CCTV_ZIP = RAW_DIR / "cctv_images.zip"
CCTV_INFO_CSV = RAW_DIR / "cctv_info.csv"

# Date range of the CCTV images (from notebooks/01_explore_cctv.ipynb)
START_DATE = "2026-08-25"   
END_DATE = "2026-08-31"  

# OpenAQ station IDs near cctv cameras.
OPENAQ_LOCATION_IDS = [
    225684, 225679, 2352, 225647, 368403, 5545, 225667, 225631,
    225612, 368396, 225624, 225688, 225622, 225641, 225673, 225614,
    2375, 225642, 225656, 225689, 225635, 225653, 225633, 225580,
]

# Vehicle counting (YOLO). Chosen in notebooks/03_try_yolo.ipynb, see docs/data_notes.md
YOLO_MODEL = "yolo11m.pt"   # medium: more vehicles and better classes than n/s, ~28 ms/image on GPU
YOLO_IMGSZ = 640            # images are only 352x288; larger sizes blur cars into "bus"/"truck"
VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}   # COCO class ids
# Minimum confidence per vehicle type. Low-confidence "truck" boxes were mostly
# buildings, kiosks and railings; low-confidence cars and motorcycles were real.
CLASS_CONF = {"car": 0.15, "motorcycle": 0.15, "bus": 0.30, "truck": 0.30}
YOLO_BATCH = 16             # images per model call
YOLO_SAVE_EVERY = 1000      # write to the lake every N images: safe to stop and resume

# Weather (Open-Meteo archive). Precipitation = total of the PRECEDING hour.
WEATHER_HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
]

# Image quality flags
BLANK_BRIGHTNESS = 250 
NIGHT_START_HOUR = 19  
NIGHT_END_HOUR = 6

# PM2.5 daily value: a 24 h average must end within this many hours of midnight
PM25_MAX_SHIFT_HOURS = 3

MIN_USABLE_PER_HOUR = 3
RAIN_MIN_MM = 0.5

# Gold: camera -> PM2.5 station matching
MIN_STATION_DAYS = 5    
MAX_STATION_KM = 5.0   

# Road personalities (KMeans), chosen in notebooks/05_road_personalities.ipynb:
CLUSTER_K = 4
CLUSTER_SEED = 0