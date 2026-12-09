"""Export the tables the dashboard reads into small Parquet files."""
from pathlib import Path

from src.lake import connect

SNAPSHOT_DIR = Path("dashboard/snapshot")

TABLES = {
    "silver.cameras": "*",
    "silver.stations": "*",
    "silver.images": "camera_id, is_usable, is_blank, is_stale", 
    "gold.camera_hourly": "*",
    "gold.camera_profile": "*",
    "gold.camera_cluster": "*",
    "gold.prediction_scores": "*",
    "gold.rain_effect": "*",
    "gold.rain_effect_by_day": "*",
    "gold.station_daily": "*",
    "gold.pm25_traffic_tests": "*",
}


def main():
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    for old in SNAPSHOT_DIR.glob("*.parquet"):
        old.unlink() 

    con = connect(read_only=True)
    try:
        for table, columns in TABLES.items():
            path = (SNAPSHOT_DIR / f"{table}.parquet").as_posix()
            con.execute(f"COPY (SELECT {columns} FROM {table}) "
                        f"TO '{path}' (FORMAT parquet, COMPRESSION zstd)")
            rows = con.execute(f"SELECT COUNT(*) FROM '{path}'").fetchall()[0][0]
            print(f"  {path}: {rows} rows, {Path(path).stat().st_size / 1024:.0f} KB")
    finally:
        con.close()


if __name__ == "__main__":
    main()