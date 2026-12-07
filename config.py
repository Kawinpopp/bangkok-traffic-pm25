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