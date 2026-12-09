"""Bangkok Traffic Pulse: dashboard.

Run from the project root:  streamlit run dashboard/app.py
Shows silver/gold tables only; build them with python -m src.pipeline.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.tabs import about, personalities, pulse

st.set_page_config(page_title="Bangkok Traffic Pulse", layout="wide")
st.title("Bangkok Traffic Pulse")
st.caption("100 BMA CCTV cameras, 25-31 Aug 2026. Vehicles counted with YOLO. "
           "Traffic index 1.0 = normal for that camera.")

with st.sidebar:
    if st.button("Reload data"):
        st.cache_data.clear()
    st.caption("Click after running the pipeline again.")


def coming_soon() -> None:
    st.info("Coming in the next steps of Lesson 16.")

PAGES = {
    "Traffic pulse": pulse.render,
    "Road personalities": personalities.render,
    "Prediction & rain": coming_soon,
    "PM2.5": coming_soon,
    "About the data": about.render,
}
page = st.radio("Page", list(PAGES), horizontal=True, label_visibility="collapsed")
PAGES[page]()