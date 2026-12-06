"""Bangkok Traffic vs PM2.5: dashboard.

Run from the project root:  streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

# Streamlit puts dashboard/ on the import path, not the project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pydeck as pdk
import streamlit as st

from src.lake import connect

st.set_page_config(page_title="Bangkok Traffic vs PM2.5", layout="wide")


@st.cache_data
def load_cameras():
    """Read the camera list once; open the lake read-only and close it right away."""
    con = connect(read_only=True)
    try:
        return con.sql("""
            SELECT camera_id,
                   location_en,
                   location,
                   latitude::DOUBLE  AS lat,
                   longitude::DOUBLE AS lon,
                   image_count::INT  AS images
            FROM bronze.cameras
        """).df()
    finally:
        con.close()


cams = load_cameras()

st.title("Bangkok Traffic vs PM2.5")
st.subheader(f"{len(cams)} CCTV cameras")

layer = pdk.Layer(
    "ScatterplotLayer",
    data=cams,
    get_position="[lon, lat]",
    get_radius=120,
    get_fill_color=[220, 50, 50, 200],
    pickable=True,
)
view = pdk.ViewState(latitude=cams["lat"].mean(), longitude=cams["lon"].mean(), zoom=11)
st.pydeck_chart(pdk.Deck(
    layers=[layer],
    initial_view_state=view,
    tooltip={"text": "Camera {camera_id}\n{location_en}\n{location}"},
))

st.caption(
    f"Cameras span lat {cams['lat'].min():.3f}–{cams['lat'].max():.3f}, "
    f"lon {cams['lon'].min():.3f}–{cams['lon'].max():.3f}"
)
st.dataframe(cams, hide_index=True)