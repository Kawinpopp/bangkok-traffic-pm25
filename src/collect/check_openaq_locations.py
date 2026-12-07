"""Check candidate OpenAQ stations -> bronze.openaq_locations.

For each ID in OPENAQ_LOCATION_IDS: does it have data on START_DATE,
what is its name, what does it measure, where is it, and how far is
the nearest camera? Names and coordinates come from the data itself.
"""
import pandas as pd

from config import OPENAQ_LOCATION_IDS, START_DATE
from src.collect.openaq_archive import read_day
from src.geo import nearest
from src.lake import connect


def check_station(con, location_id: int, day: pd.Timestamp) -> dict:
    """One row describing a candidate station."""
    df = read_day(con, location_id, day)
    if df is None:
        return {"location_id": location_id, "name": None, "has_data": False,
                "parameters": None, "lat": None, "lon": None}
    return {
        "location_id": location_id,
        "name": df["location"].iloc[0],
        "has_data": True,
        "parameters": ",".join(sorted(df["parameter"].unique())),
        "lat": float(df["lat"].iloc[0]),
        "lon": float(df["lon"].iloc[0]),
    }


def main() -> None:
    con = connect()
    day = pd.Timestamp(START_DATE)

    print(f"Checking {len(OPENAQ_LOCATION_IDS)} stations on {START_DATE} ...")
    stations = pd.DataFrame([check_station(con, i, day) for i in OPENAQ_LOCATION_IDS])
    stations["checked_day"] = START_DATE

    cams = con.sql("""
        SELECT camera_id, latitude::DOUBLE AS lat, longitude::DOUBLE AS lon
        FROM bronze.cameras
    """).df()

    usable = stations[stations["has_data"]]
    if usable.empty:
        print("No station has data on", START_DATE)
    else:
        # Each station: which camera is closest?
        report = nearest(usable, cams, "camera_id").sort_values("nearest_km")
        print(report[["location_id", "name", "parameters", "nearest_camera_id", "nearest_km"]]
              .to_string(index=False))

        # Each camera: is there a station close enough?
        coverage = nearest(cams, usable, "location_id")
        print()
        for km in (2, 3, 5):
            n = (coverage["nearest_km"] <= km).sum()
            print(f"Cameras with a station within {km} km: {n}/{len(cams)}")

    no_data = stations.loc[~stations["has_data"], "location_id"].tolist()
    if no_data:
        print("\nNo data on", START_DATE, "->", no_data)

    con.register("new_rows", stations)
    con.execute("""
        CREATE OR REPLACE TABLE bronze.openaq_locations AS
        SELECT *, current_timestamp AS ingested_at FROM new_rows
    """)
    con.unregister("new_rows")
    print(f"\nSaved {len(stations)} stations to bronze.openaq_locations")


if __name__ == "__main__":
    main()