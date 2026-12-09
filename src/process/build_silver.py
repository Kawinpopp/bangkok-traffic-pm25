"""Bronze -> silver"""
from config import (BLANK_BRIGHTNESS, NIGHT_END_HOUR, NIGHT_START_HOUR,
                    PM25_MAX_SHIFT_HOURS)
from src.lake import connect


def build_cameras(con) -> None:
    con.execute("""
        CREATE OR REPLACE TABLE silver.cameras AS
        SELECT camera_id::INTEGER AS camera_id,
               CASE WHEN location_en IS NULL OR TRIM(location_en) IN ('', '0', 'connect BMAcctv')
                    THEN location
                    ELSE regexp_replace(TRIM(location_en), '^[0-9]+/[0-9]+ +', '')
               END AS name,
               location AS name_th,
               latitude::DOUBLE AS lat,
               longitude::DOUBLE AS lon,
               image_count::INTEGER AS image_count
        FROM bronze.cameras
    """)


def build_images(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE silver.images AS
        WITH base AS (
            SELECT i.zip_path,
                   i.folder_camera_id::INTEGER AS camera_id,
                   strptime(i.date_text || i.time_text, '%Y%m%d%H%M%S') AS taken_at,
                   v.car, v.motorcycle, v.bus, v.truck,
                   v.mean_brightness, v.error,
                   v.model, v.imgsz, v.class_conf
            FROM bronze.cctv_images i
            LEFT JOIN bronze.vehicle_counts v USING (zip_path)
        ),
        previous AS (  -- previous NORMAL image (blank frames are skipped)
            SELECT zip_path,
                   LAG(mean_brightness) OVER (
                       PARTITION BY camera_id ORDER BY taken_at) AS prev_brightness
            FROM base
            WHERE mean_brightness <= {BLANK_BRIGHTNESS}
        ),
        flagged AS (
            SELECT b.*,
                   b.car + b.motorcycle + b.bus + b.truck AS vehicles,
                   hour(b.taken_at) AS hour,
                   b.car IS NOT NULL AND b.error IS NULL AS is_counted,
                   COALESCE(b.mean_brightness > {BLANK_BRIGHTNESS}, FALSE) AS is_blank,
                   COALESCE(b.mean_brightness = p.prev_brightness, FALSE) AS is_stale,
                   hour(b.taken_at) >= {NIGHT_START_HOUR}
                       OR hour(b.taken_at) < {NIGHT_END_HOUR} AS is_night
            FROM base b
            LEFT JOIN previous p USING (zip_path)
        )
        SELECT *, is_counted AND NOT is_blank AND NOT is_stale AS is_usable
        FROM flagged
    """)


def build_pm25_hourly(con):
    bad = con.execute("""
        SELECT COUNT(*) FROM bronze.openaq_measurements
        WHERE parameter = 'pm25' AND datetime NOT LIKE '%+07:00'
    """).fetchall()[0][0]
    if bad:
        raise ValueError(f"{bad} PM2.5 rows are not +07:00; "
                         "dropping the zone would shift their hours.")

    dups = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT location_id, datetime FROM bronze.openaq_measurements
            WHERE parameter = 'pm25'
            GROUP BY ALL HAVING COUNT(*) > 1
        )
    """).fetchall()[0][0]
    if dups:
        raise ValueError(f"{dups} duplicated PM2.5 readings in bronze; "
                         "rerun python -m src.collect.scrape_openaq.")
    con.execute("""
        CREATE OR REPLACE TABLE silver.pm25_hourly AS
        SELECT location_id::INTEGER AS station_id,
               LEFT(datetime, 19)::TIMESTAMP AS time_local,
               CASE WHEN value::DOUBLE >= 0 THEN value::DOUBLE END AS pm25_24h
        FROM bronze.openaq_measurements
        WHERE parameter = 'pm25'
    """)


def build_pm25_daily(con):
    earliest = 24 - PM25_MAX_SHIFT_HOURS
    con.execute(f"""
        CREATE OR REPLACE TABLE silver.pm25_daily AS
        WITH days AS (  -- 00:00 belongs to the day that just ended
            SELECT station_id,
                   CAST(time_local - INTERVAL 1 HOUR AS DATE) AS date,
                   COUNT(pm25_24h) AS hours_reported
            FROM silver.pm25_hourly
            GROUP BY ALL
        ),
        best AS (  -- latest value in [D {earliest}:00, D+1 00:00]
            SELECT d.station_id, d.date,
                   arg_max(h.pm25_24h, h.time_local) AS pm25_24h,
                   MAX(h.time_local) AS value_time
            FROM days d
            JOIN silver.pm25_hourly h
              ON h.station_id = d.station_id
             AND h.pm25_24h IS NOT NULL
             AND h.time_local BETWEEN d.date + INTERVAL {earliest} HOUR
                                  AND d.date + INTERVAL 1 DAY
            GROUP BY ALL
        )
        SELECT d.station_id, d.date, b.pm25_24h, b.value_time,
               date_diff('hour', b.value_time, d.date + INTERVAL 1 DAY) AS shift_hours,
               d.hours_reported
        FROM days d
        LEFT JOIN best b USING (station_id, date)
    """)


def build_stations(con):
    con.execute("""
        CREATE OR REPLACE TABLE silver.stations AS
        WITH hourly AS (
            SELECT station_id, COUNT(pm25_24h) AS hours_reported
            FROM silver.pm25_hourly GROUP BY ALL
        ),
        daily AS (
            SELECT station_id, COUNT(*) AS days, COUNT(pm25_24h) AS days_with_value
            FROM silver.pm25_daily GROUP BY ALL
        )
        SELECT l.location_id::INTEGER AS station_id,
               l.name,
               l.lat::DOUBLE AS lat,
               l.lon::DOUBLE AS lon,
               h.hours_reported,
               d.days,
               d.days_with_value
        FROM bronze.openaq_locations l
        JOIN hourly h ON h.station_id = l.location_id::INTEGER
        JOIN daily d ON d.station_id = h.station_id
    """)


def build_weather_hourly(con):
    con.execute("""
        CREATE OR REPLACE TABLE silver.weather_hourly AS
        SELECT point_type,
               point_id::INTEGER AS point_id,
               strptime(time_local, '%Y-%m-%dT%H:%M') AS time_local,
               temperature_2m::DOUBLE AS temp_c,
               relative_humidity_2m::DOUBLE AS humidity_pct,
               precipitation::DOUBLE AS rain_mm_prev_hour,
               wind_speed_10m::DOUBLE AS wind_kmh,
               wind_direction_10m::DOUBLE AS wind_dir_deg,
               grid_lat::DOUBLE AS grid_lat,
               grid_lon::DOUBLE AS grid_lon
        FROM bronze.weather_hourly
    """)


STEPS = [  
    ("cameras", build_cameras),
    ("images", build_images),
    ("pm25_hourly", build_pm25_hourly),
    ("pm25_daily", build_pm25_daily),
    ("stations", build_stations),
    ("weather_hourly", build_weather_hourly),
]


def main():
    con = connect()
    for name, step in STEPS:
        step(con)
        n = con.execute(f"SELECT COUNT(*) FROM silver.{name}").fetchall()[0][0]
        print(f"  silver.{name}: {n} rows")


if __name__ == "__main__":
    main()