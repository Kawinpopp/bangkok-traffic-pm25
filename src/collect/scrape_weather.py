"""Open-Meteo historical weather -> bronze.weather_hourly.
"""
import time

import pandas as pd
import requests

from config import END_DATE, START_DATE, WEATHER_HOURLY_VARS
from src.lake import connect

URL = "https://archive-api.open-meteo.com/v1/archive"
HEADERS = {"User-Agent": "bangkok-traffic-pm25 (student project)"}
CHUNK = 50                     
SLEEP_SECONDS = 1.0            
MARGIN = pd.Timedelta(days=1)  


def load_points(con) -> pd.DataFrame:
    """Every camera and every PM2.5 station with data, as one list of points."""
    cams = con.sql("""
        SELECT 'camera' AS point_type, camera_id AS point_id,
               latitude::DOUBLE AS lat, longitude::DOUBLE AS lon
        FROM bronze.cameras
    """).df()
    stations = con.sql("""
        SELECT 'station' AS point_type, CAST(location_id AS VARCHAR) AS point_id, lat, lon
        FROM bronze.openaq_locations WHERE has_data
    """).df()
    return pd.concat([cams, stations], ignore_index=True)


def fetch(points: pd.DataFrame, start: str, end: str) -> list[dict]:
    """One request for many points. Returns one answer per point, in order."""
    params = {
        "latitude": ",".join(f"{v:.5f}" for v in points["lat"]),
        "longitude": ",".join(f"{v:.5f}" for v in points["lon"]),
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(WEATHER_HOURLY_VARS),
        "timezone": "Asia/Bangkok",
    }
    resp = requests.get(URL, params=params, headers=HEADERS, timeout=120)
    if resp.status_code != 200:
        raise RuntimeError(f"Open-Meteo HTTP {resp.status_code}: {resp.text[:300]}")
    payload = resp.json()
    return payload if isinstance(payload, list) else [payload]  


def to_rows(points: pd.DataFrame, answers: list[dict]) -> pd.DataFrame:
    """One row per point and hour, values as text (bronze rule)."""
    if len(answers) != len(points):
        raise ValueError(f"Asked for {len(points)} points, got {len(answers)} answers")
    frames = []
    for p, ans in zip(points.itertuples(), answers):  
        df = pd.DataFrame(ans["hourly"]).rename(columns={"time": "time_local"})
        df.insert(0, "point_type", p.point_type)
        df.insert(1, "point_id", str(p.point_id))
        df["grid_lat"] = ans.get("latitude")
        df["grid_lon"] = ans.get("longitude")
        frames.append(df)
    return pd.concat(frames, ignore_index=True).astype("string")


def main() -> None:
    con = connect()
    points = load_points(con)
    con.close()  

    start = f"{pd.Timestamp(START_DATE) - MARGIN:%Y-%m-%d}"
    end = f"{pd.Timestamp(END_DATE) + MARGIN:%Y-%m-%d}"
    print(f"Weather for {len(points)} points, {start} to {end}")

    frames = []
    for i in range(0, len(points), CHUNK):
        chunk = points.iloc[i:i + CHUNK]
        frames.append(to_rows(chunk, fetch(chunk, start, end)))
        print(f"  points {i + 1}-{i + len(chunk)} done")
        time.sleep(SLEEP_SECONDS)
    data = pd.concat(frames, ignore_index=True)

    con = connect()
    con.register("new_rows", data)
    con.execute("""
        CREATE OR REPLACE TABLE bronze.weather_hourly AS
        SELECT *, current_timestamp AS ingested_at FROM new_rows
    """)
    con.unregister("new_rows")
    cells = data[["grid_lat", "grid_lon"]].drop_duplicates().shape[0]
    print(f"Saved {len(data)} rows to bronze.weather_hourly "
          f"({len(points)} points fall into {cells} weather grid cells)")


if __name__ == "__main__":
    main()