"""OpenAQ archive -> bronze.openaq_measurements (stations in OPENAQ_LOCATION_IDS).
"""
import pandas as pd

from config import END_DATE, OPENAQ_LOCATION_IDS, START_DATE
from src.collect.openaq_archive import read_day
from src.lake import connect

MARGIN = pd.Timedelta(days=1)


def save(con, data: pd.DataFrame, first: str, last: str) -> None:
    """Delete-then-insert for these stations and dates, so reruns never duplicate."""
    con.register("new_rows", data)
    con.execute("BEGIN TRANSACTION")
    con.execute("""
        CREATE TABLE IF NOT EXISTS bronze.openaq_measurements AS
        SELECT *, current_timestamp AS ingested_at FROM new_rows LIMIT 0
    """)
    con.execute("""
        DELETE FROM bronze.openaq_measurements
        WHERE location_id IN (SELECT DISTINCT location_id FROM new_rows)
          AND CAST(LEFT(datetime, 19)::TIMESTAMP - INTERVAL 1 HOUR AS DATE)
              BETWEEN ?::DATE AND ?::DATE
    """, [first, last])
    con.execute("""
        INSERT INTO bronze.openaq_measurements
        SELECT *, current_timestamp FROM new_rows
    """)
    con.execute("COMMIT")
    con.unregister("new_rows")


def main() -> None:
    con = connect()
    days = pd.date_range(pd.Timestamp(START_DATE) - MARGIN, pd.Timestamp(END_DATE) + MARGIN)
    print(f"{len(OPENAQ_LOCATION_IDS)} stations x {len(days)} days "
          f"({days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d})")

    frames, missing = [], 0
    for location_id in OPENAQ_LOCATION_IDS:
        found = 0
        for day in days:
            df = read_day(con, location_id, day)
            if df is None:
                missing += 1
            else:
                frames.append(df)
                found += 1
        print(f"  {location_id}: {found}/{len(days)} days")

    if not frames:
        print("Nothing downloaded.")
        return

    data = pd.concat(frames, ignore_index=True)
    first, last = f"{days[0]:%Y-%m-%d}", f"{days[-1]:%Y-%m-%d}"
    save(con, data, first, last)
    n = con.execute("SELECT COUNT(*) FROM bronze.openaq_measurements").fetchall()[0][0]
    print(f"Downloaded {len(data)} rows ({missing} station-days missing); "
          f"bronze.openaq_measurements now has {n} rows")


if __name__ == "__main__":
    main()