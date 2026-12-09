"""Bangkok Traffic Pulse: dashboard.

Run from the project root:  streamlit run dashboard/app.py
Shows silver/gold tables only; build them with python -m src.pipeline.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.tabs import about, personalities, pm25, prediction, pulse
from dashboard.data import source as data_source

st.set_page_config(page_title="Bangkok Traffic Pulse", layout="wide")

page = st.navigation([
    st.Page(pulse.render, title="Traffic pulse", url_path="pulse", default=True),
    st.Page(personalities.render, title="Road personalities", url_path="personalities"),
    st.Page(prediction.render, title="Prediction & rain", url_path="prediction"),
    st.Page(pm25.render, title="PM2.5", url_path="pm25"),
    st.Page(about.render, title="About the data", url_path="about"),
], position="top")

st.title("Bangkok Traffic Pulse")
st.caption("100 BMA CCTV cameras, 25-31 Aug 2026. Vehicles counted with YOLO. "
           "Traffic index 1.0 = normal for that camera.")

with st.sidebar:
    if st.button("Reload data"):
        st.cache_data.clear()
    st.caption("Click after running the pipeline again.")
    st.caption(f"Data source: {data_source()}")

page.run()