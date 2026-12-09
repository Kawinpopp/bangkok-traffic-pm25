import plotly.express as px
import streamlit as st

from config import NIGHT_START_HOUR
from dashboard.data import query, require

COLORS = {
    "morning_peak": "#2563eb",
    "evening_peak": "#f97316",
    "evening_surge": "#dc2626",
    "sharp_double_peak": "#9333ea",
}
DESCRIPTIONS = {
    "morning_peak": "busiest at 07-08h, flat afternoon",
    "evening_peak": "flat morning, rising to a 17h peak",
    "evening_surge": "almost empty at dawn, very strong evening peak (outbound arterial roads)",
    "sharp_double_peak": "sharp 07h peak, quiet midday, second peak at 15-16h",
}


def render():
    if not require("gold.camera_cluster", "gold.camera_profile", "silver.cameras"):
        return

    cams = query("""
        SELECT k.camera_id, c.name, c.lat, c.lon, k.personality, k.distance_to_center
        FROM gold.camera_cluster k
        JOIN silver.cameras c USING (camera_id)
        ORDER BY k.personality, k.distance_to_center
    """)
    counts = cams["personality"].value_counts()
    st.markdown(
        f"**KMeans grouped {len(cams)} cameras by the shape of their weekday into "
        f"{len(counts)} road personalities.** Most roads peak either in the morning "
        f"({counts.get('morning_peak', 0)} cameras) or in the evening "
        f"({counts.get('evening_peak', 0)}).")

    left, right = st.columns([3, 2])
    with left:
        fig = px.scatter_map(
            cams, lat="lat", lon="lon", color="personality",
            color_discrete_map=COLORS, hover_name="name",
            hover_data={"camera_id": True, "lat": False, "lon": False},
            map_style="carto-positron", zoom=10.5, height=550)
        fig.update_traces(marker={"size": 11})
        st.plotly_chart(fig, width="stretch")

    with right:
        day_type = st.radio("Profile of", ["weekday", "weekend"], horizontal=True,
                            key="personality_day")
        profiles = query("""
            SELECT k.personality, p.hour, AVG(p.traffic_index) AS traffic_index
            FROM gold.camera_profile p
            JOIN gold.camera_cluster k USING (camera_id)
            WHERE p.day_type = ? AND p.hour < ?
            GROUP BY ALL
            ORDER BY k.personality, p.hour
        """, (day_type, NIGHT_START_HOUR))
        fig = px.line(profiles, x="hour", y="traffic_index", color="personality",
                      color_discrete_map=COLORS, markers=True,
                      title=f"Mean {day_type} profile (daylight hours)")
        fig.add_hline(y=1, line_dash="dot")
        st.plotly_chart(fig, width="stretch")

    for name, text in DESCRIPTIONS.items():
        st.markdown(f"- **{name}** ({counts.get(name, 0)}): {text}")
    st.caption(
        "Names describe the shape, not the cause. sharp_double_peak is likely school "
        "traffic: several of its cameras face large schools (Triam Udom Suksa, "
        "Chitralada) and its peaks disappear at weekends. Switch to 'weekend': all "
        "personalities look alike, so they are personalities of working and school days. "
        "Clusters overlap (roads form a spectrum). Details: docs/findings.md.")

    with st.expander("Cameras by personality (most typical first)"):
        st.dataframe(cams[["personality", "camera_id", "name", "distance_to_center"]].round(2),
                     hide_index=True, width="stretch")