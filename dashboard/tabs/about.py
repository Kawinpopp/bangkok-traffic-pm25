import pydeck as pdk
import streamlit as st

from dashboard.data import query, require
from src.geo import nearest


def render() -> None:
    if not require("silver.cameras", "silver.stations", "silver.images"):
        return

    st.markdown("Every average in this dashboard uses **usable** images only.")
    q = query("""
        SELECT COUNT(*) AS images,
               COUNT(*) FILTER (WHERE is_usable) AS usable,
               COUNT(*) FILTER (WHERE is_blank) AS blank,
               COUNT(*) FILTER (WHERE is_stale) AS stale
        FROM silver.images
    """).iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Images", f"{q['images']:,}")
    c2.metric("Usable", f"{q['usable']:,}")
    c3.metric("Blank (white)", f"{q['blank']:,}")
    c4.metric("Stale (frozen)", f"{q['stale']:,}")
    st.caption("Blank: white frames during the daily system restart (~07:15-08:45). "
               "Stale: a frozen camera repeating an old picture (same brightness, "
               "different file). From 19:00 YOLO undercounts in the dark.")

    cams = query("SELECT camera_id, name, lat, lon FROM silver.cameras")
    stations = query("SELECT station_id, name, lat, lon FROM silver.stations")

    st.subheader(f"{len(cams)} cameras (red) and {len(stations)} PM2.5 stations (blue)")
    layers = [
        pdk.Layer("ScatterplotLayer", data=cams, get_position="[lon, lat]",
                  get_radius=120, get_fill_color=[220, 50, 50, 200], pickable=True),
        pdk.Layer("ScatterplotLayer", data=stations, get_position="[lon, lat]",
                  get_radius=250, get_fill_color=[30, 90, 220, 160], pickable=True),
    ]
    view = pdk.ViewState(latitude=cams["lat"].mean(), longitude=cams["lon"].mean(), zoom=11)
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view,
                             tooltip={"text": "{name}"}))

    coverage = nearest(cams, stations, "station_id")
    km = st.slider("Max distance from camera to station (km)", 1.0, 10.0, 3.0, 0.5)
    st.metric("Cameras with a station in range",
              f"{(coverage['nearest_km'] <= km).sum()} / {len(cams)}")