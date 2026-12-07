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
from src.geo import nearest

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

@st.cache_data
def load_stations():
    """OpenAQ stations that have data. None if the check script has not run yet."""
    con = connect(read_only=True)
    try:
        return con.sql("""
            SELECT location_id, name, parameters, lat, lon
            FROM bronze.openaq_locations
            WHERE has_data
        """).df()
    except Exception:
        return None
    finally:
        con.close()

cams = load_cameras()
stations = load_stations()

st.title("Bangkok Traffic vs PM2.5")
st.subheader(f"{len(cams)} CCTV cameras (red) and PM2.5 stations (blue)")

layers = [pdk.Layer(
    "ScatterplotLayer", data=cams, get_position="[lon, lat]",
    get_radius=120, get_fill_color=[220, 50, 50, 200], pickable=True,
)]
if stations is not None and not stations.empty:
    layers.append(pdk.Layer(
        "ScatterplotLayer", data=stations, get_position="[lon, lat]",
        get_radius=250, get_fill_color=[30, 90, 220, 160], pickable=True,
    ))

view = pdk.ViewState(latitude=cams["lat"].mean(), longitude=cams["lon"].mean(), zoom=11)
st.pydeck_chart(pdk.Deck(
    layers=layers,
    initial_view_state=view,
    tooltip={"text": "{camera_id}{location_id}\n{location_en}{name}"},
))

if stations is None or stations.empty:
    st.info("No stations yet. Run: python -m src.collect.check_openaq_locations")
else:
    coverage = nearest(cams, stations, "location_id")
    km = st.slider("Max distance from camera to station (km)", 1.0, 10.0, 3.0, 0.5)
    in_range = (coverage["nearest_km"] <= km).sum()
    st.metric("Cameras with a station in range", f"{in_range} / {len(cams)}")
    st.dataframe(
        coverage[["camera_id", "location_en", "nearest_location_id", "nearest_km"]]
        .sort_values("nearest_km", ascending=False),
        hide_index=True,
    )