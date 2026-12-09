"""Animated map of the city traffic pulse"""
import pandas as pd
import plotly.express as px

from config import NIGHT_START_HOUR
from src.lake import connect

DAY_TYPES = ("weekday", "weekend")

INDEX_RANGE = (0.4, 1.6)


def pulse_data(day_type: str = "weekday") -> pd.DataFrame:
    # Mean traffic_index per camera and hour over all weekdays or weekend days.

    if day_type not in DAY_TYPES:
        raise ValueError(f"day_type must be one of {DAY_TYPES}, not {day_type!r}")
    weekend = day_type == "weekend"

    con = connect(read_only=True)
    try:
        data = con.execute("""
            SELECT h.camera_id, c.name, c.lat, c.lon, h.hour,
                   AVG(h.traffic_index) AS traffic_index,
                   AVG(h.vehicles) AS vehicles,
                   COUNT(*) AS days
            FROM gold.camera_hourly h
            JOIN silver.cameras c USING (camera_id)
            WHERE h.is_reliable AND (h.weekday >= 6) = ?
            GROUP BY ALL
            ORDER BY h.hour, h.camera_id
        """, [weekend]).df()
    finally:
        con.close()

    data["frame"] = data["hour"].map(
        lambda h: f"{h:02d}:00" + (" (dark: undercount)" if h >= NIGHT_START_HOUR else ""))
    return data


def pulse_figure(data: pd.DataFrame, title: str = "Bangkok traffic pulse"):
    fig = px.scatter_map(
        data, lat="lat", lon="lon",
        color="traffic_index", range_color=INDEX_RANGE,
        color_continuous_scale="RdBu_r",          # blue = quieter, red = busier
        animation_frame="frame", animation_group="camera_id",
        hover_name="name",
        hover_data={"traffic_index": ":.2f", "vehicles": ":.1f", "days": True,
                    "camera_id": True, "lat": False, "lon": False, "frame": False},
        map_style="carto-positron",               # free, no API key
        center={"lat": data["lat"].mean(), "lon": data["lon"].mean()},
        zoom=10.5, height=650, title=title,
    )
    fig.update_traces(marker={"size": 11})
    fig.update_layout(coloraxis_colorbar={"title": "traffic index<br>(1.0 = normal)"})

    # Slow the animation down so each hour can be read (default is too fast).
    play = fig.layout.updatemenus[0].buttons[0].args[1]
    play["frame"]["duration"] = 800
    play["transition"]["duration"] = 300
    return fig