"""Shared helpers for the OpenAQ archive on AWS (public, no key needed).

One gzip CSV per station per day:
  records/csv.gz/locationid=<id>/year=<YYYY>/month=<MM>/location-<id>-<YYYYMMDD>.csv.gz
"""
import duckdb
import pandas as pd

BASE_URL = "https://openaq-data-archive.s3.amazonaws.com/records/csv.gz"


def file_url(location_id: int, day: pd.Timestamp) -> str:
    """URL of one station-day file."""
    return (f"{BASE_URL}/locationid={location_id}/year={day:%Y}/month={day:%m}/"
            f"location-{location_id}-{day:%Y%m%d}.csv.gz")


def read_day(con, location_id: int, day: pd.Timestamp) -> pd.DataFrame | None:
    """Read one station-day file, all values as text. None if the file does not exist."""
    url = file_url(location_id, day)
    try:
        return con.sql(f"""
            SELECT *, '{url}' AS source_url
            FROM read_csv('{url}', all_varchar = true, hive_partitioning = false)
        """).df()
    except duckdb.HTTPException as ex:
        if "404" in str(ex):
            return None    
        raise                