"""Bangkok Traffic Pulse: dashboard.

Run from the project root:  streamlit run dashboard/app.py
Shows silver/gold tables only; build them with python -m src.pipeline.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.tabs import about

st.set_page_config(page_title="Bangkok Traffic Pulse", layout="wide")
st.title("Bangkok Traffic Pulse")
st.caption("100 BMA CCTV cameras, 25-31 Aug 2026. Vehicles counted with YOLO. "
           "Traffic index 1.0 = normal for that camera.")

with st.sidebar:
    if st.button("Reload data"):
        st.cache_data.clear()
    st.caption("Click after running the pipeline again.")

pulse_tab, personality_tab, prediction_tab, pm25_tab, about_tab = st.tabs(
    ["🫀 Traffic pulse", "🛣️ Road personalities", "🔮 Prediction & rain",
     "🌫️ PM2.5", "🔍 About the data"])

for tab in (pulse_tab, personality_tab, prediction_tab, pm25_tab):
    with tab:
        st.info("Coming soon")
with about_tab:
    about.render()