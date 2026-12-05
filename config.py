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