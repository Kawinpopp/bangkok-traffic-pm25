"""Project settings."""
from pathlib import Path

LAKE_DIR = Path("data/lake")
LAKE_CATALOG = LAKE_DIR / "catalog.ducklake"
LAKE_DATA_PATH = LAKE_DIR / "files"

LAYERS = ("bronze", "silver", "gold")