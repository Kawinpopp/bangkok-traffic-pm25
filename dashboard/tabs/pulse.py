import plotly.express as px
import streamlit as st

from config import NIGHT_START_HOUR
from dashboard.data import pulse, query, require
from src.analysis.maps import pulse_figure


def render():
    if not require("gold.camera_hourly", "gold.camera_profile", "silver.cameras"):
        return

    city = query("""
        SELECT CASE WHEN weekday >= 6 THEN 'weekend' ELSE 'weekday' END AS day_type,
               hour, AVG(traffic_index) AS traffic_index
        FROM gold.camera_hourly
        WHERE is_reliable
        GROUP BY ALL
        ORDER BY day_type, hour
    """)

    # Headline from the data, not typed by hand: it updates when the pipeline reruns
    light = city[city["hour"] < NIGHT_START_HOUR]
    peak = light.loc[light.groupby("day_type")["traffic_index"].idxmax()].set_index("day_type")
    wd, we = peak.loc["weekday"], peak.loc["weekend"]
    st.markdown(
        f"**Weekdays peak at {int(wd['hour']):02d}:00 (index {wd['traffic_index']:.2f}); "
        f"weekends have one late peak at {int(we['hour']):02d}:00 "
        f"({we['traffic_index']:.2f}).** The difference between them is commuting.")

    day_type = st.radio("Day", ["weekday", "weekend"], horizontal=True)
    st.plotly_chart(
        pulse_figure(pulse(day_type), f"Typical {day_type}: traffic index of each camera"),
        width="stretch")
    st.caption("Press ▶ to play the day. Blue = quieter than that camera's normal, "
               "red = busier. The colour scale is the same in every frame. "
               "Frames from 19:00 are dark: YOLO undercounts, so they look too blue.")

    fig = px.line(city, x="hour", y="traffic_index", color="day_type", markers=True,
                  title="City pulse: mean traffic index by hour (1.0 = normal)")
    fig.add_hline(y=1, line_dash="dot")
    fig.add_vrect(x0=NIGHT_START_HOUR - 0.5, x1=city["hour"].max() + 0.5,
                  fillcolor="grey", opacity=0.15, annotation_text="dark: YOLO undercounts")
    st.plotly_chart(fig, width="stretch")