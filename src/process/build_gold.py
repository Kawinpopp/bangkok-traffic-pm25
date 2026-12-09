"""Silver -> gold"""
from config import (MAX_STATION_KM, MIN_STATION_DAYS, MIN_USABLE_PER_HOUR,
                    NIGHT_START_HOUR, RAIN_MIN_MM)
from src.geo import nearest
from src.lake import connect


def build_camera_hourly(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE gold.camera_hourly AS
        WITH counts AS (
            SELECT camera_id,
                   date_trunc('hour', taken_at) AS hour_start,
                   CAST(taken_at AS DATE) AS date,
                   isodow(taken_at) AS weekday,  -- 1 = Monday ... 7 = Sunday
                   hour,
                   COUNT(*) AS images,
                   COUNT(*) FILTER (WHERE is_usable) AS usable_images,
                   AVG(vehicles)   FILTER (WHERE is_usable) AS vehicles,
                   AVG(car)        FILTER (WHERE is_usable) AS car,
                   AVG(motorcycle) FILTER (WHERE is_usable) AS motorcycle,
                   AVG(bus)        FILTER (WHERE is_usable) AS bus,
                   AVG(truck)      FILTER (WHERE is_usable) AS truck,
                   SUM(bus + truck) FILTER (WHERE is_usable)
                       / NULLIF(SUM(vehicles) FILTER (WHERE is_usable), 0) AS heavy_share,
                   BOOL_OR(is_night) AS is_night,
                   COUNT(*) FILTER (WHERE is_usable) >= {MIN_USABLE_PER_HOUR} AS is_reliable
            FROM silver.images
            GROUP BY ALL
        ),
        profile AS (  -- step 1: typical vehicles for each hour of the day
            SELECT camera_id, hour, AVG(vehicles) AS typical
            FROM counts WHERE is_reliable
            GROUP BY ALL
        ),
        baseline AS (  -- step 2: every hour of the day weighs the same
            SELECT camera_id, AVG(typical) AS baseline_vehicles
            FROM profile GROUP BY ALL
        ),
        weather AS (  -- one row per camera per hour [hour_start, hour_start + 1h)
            SELECT point_id AS camera_id,
                   time_local - INTERVAL 1 HOUR AS hour_start,
                   rain_mm_prev_hour AS rain_mm,
                   (temp_c + LAG(temp_c) OVER w) / 2 AS temp_c,
                   (humidity_pct + LAG(humidity_pct) OVER w) / 2 AS humidity_pct
            FROM silver.weather_hourly
            WHERE point_type = 'camera'
            WINDOW w AS (PARTITION BY point_id ORDER BY time_local)
        )
        SELECT c.*, b.baseline_vehicles,
               CASE WHEN c.is_reliable
                    THEN c.vehicles / NULLIF(b.baseline_vehicles, 0)
               END AS traffic_index,
               CASE WHEN c.is_reliable
                    THEN 1 / sqrt(c.usable_images * b.baseline_vehicles)
               END AS index_noise,
               w.rain_mm, w.rain_mm >= {RAIN_MIN_MM} AS is_raining,
               w.temp_c, w.humidity_pct
        FROM counts c
        LEFT JOIN baseline b USING (camera_id)
        LEFT JOIN weather w USING (camera_id, hour_start)
    """)


def build_camera_profile(con):
    con.execute("""
        CREATE OR REPLACE TABLE gold.camera_profile AS
        SELECT camera_id,
               CASE WHEN weekday >= 6 THEN 'weekend' ELSE 'weekday' END AS day_type,
               hour,
               AVG(traffic_index) AS traffic_index,
               AVG(vehicles) AS vehicles,
               COUNT(*) AS days
        FROM gold.camera_hourly
        WHERE is_reliable
        GROUP BY ALL
    """)

def build_camera_station(con):
    cameras = con.execute("SELECT camera_id, lat, lon FROM silver.cameras").df()
    stations = con.execute(f"""
        SELECT station_id, lat, lon FROM silver.stations
        WHERE days_with_value >= {MIN_STATION_DAYS}
    """).df()

    pairs = nearest(cameras, stations, "station_id")
    pairs = pairs.rename(columns={"nearest_station_id": "station_id",
                                  "nearest_km": "distance_km"})

    con.register("pairs", pairs[["camera_id", "station_id", "distance_km"]])
    try:
        con.execute(f"""
            CREATE OR REPLACE TABLE gold.camera_station AS
            SELECT camera_id::INTEGER AS camera_id,
                   station_id::INTEGER AS station_id,
                   distance_km,
                   distance_km <= {MAX_STATION_KM} AS within_range
            FROM pairs
        """)
    finally:
        con.unregister("pairs")

def build_station_daily(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE gold.station_daily AS
        WITH traffic AS (
            SELECT s.station_id, h.date,
                   AVG(h.traffic_index) AS traffic_index,
                   AVG(h.heavy_share) AS heavy_share,
                   COUNT(DISTINCT h.camera_id) AS cameras
            FROM gold.camera_hourly h
            JOIN gold.camera_station s USING (camera_id)
            WHERE s.within_range AND h.is_reliable AND h.hour < {NIGHT_START_HOUR}
            GROUP BY ALL
        ),
        weather AS (
            SELECT point_id AS station_id,
                   CAST(time_local - INTERVAL 1 HOUR AS DATE) AS date,
                   SUM(rain_mm_prev_hour) AS rain_mm,
                   AVG(wind_kmh) AS wind_kmh
            FROM silver.weather_hourly
            WHERE point_type = 'station'
            GROUP BY ALL
        )
        SELECT p.station_id, p.date, p.pm25_24h, p.shift_hours,
               t.traffic_index, t.heavy_share, t.cameras,
               w.rain_mm, w.wind_kmh
        FROM silver.pm25_daily p
        JOIN traffic t USING (station_id, date)
        LEFT JOIN weather w USING (station_id, date)
        WHERE p.pm25_24h IS NOT NULL
    """)

STEPS = [  
    ("camera_hourly", build_camera_hourly),
    ("camera_profile", build_camera_profile),
    ("camera_station", build_camera_station),
    ("station_daily", build_station_daily),
]


def main():
    con = connect()
    for name, step in STEPS:
        step(con)
        n = con.execute(f"SELECT COUNT(*) FROM gold.{name}").fetchall()[0][0]
        print(f"  gold.{name}: {n} rows")


if __name__ == "__main__":
    main()