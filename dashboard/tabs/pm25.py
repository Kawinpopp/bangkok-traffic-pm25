import plotly.express as px
import streamlit as st

from dashboard.data import query, require
from src.analysis.pm25 import demean


def render():
    if not require("gold.pm25_traffic_tests", "gold.station_daily"):
        return

    tests = query("SELECT analysis, r, p, station_days, stations "
                  "FROM gold.pm25_traffic_tests ORDER BY analysis")
    daily = query("SELECT * FROM gold.station_daily ORDER BY station_id, date")
    raw, strictest = tests.iloc[0], tests.iloc[-1]

    if strictest["p"] > 0.05:
        st.markdown(
            f"**No evidence that local traffic raises local PM2.5.** The raw data even "
            f"suggests the opposite (r = {raw['r']:.2f}, p = {raw['p']:.3f}), but that is "
            f"the wind: remove it, or everything city-wide on each day, and the link "
            f"vanishes (r = {strictest['r']:.3f}, p = {strictest['p']:.2f}).")
    else:
        st.markdown(
            f"**After removing station and day effects, traffic and PM2.5 are related "
            f"(r = {strictest['r']:.2f}, p = {strictest['p']:.3f}).**")
    st.caption(f"{int(raw['station_days'])} station-days, {int(raw['stations'])} stations "
               "with a camera within 5 km, 7 days in the rainy season. "
               "PM2.5 = daily (24 h) value; traffic = daytime index of nearby cameras.")

    left, right = st.columns(2)
    with left:
        fig = px.scatter(daily, x="traffic_index", y="pm25_24h", color="wind_kmh",
                         color_continuous_scale="Viridis", hover_data=["station_id", "date"],
                         title="Raw data, coloured by wind (km/h)")
        st.plotly_chart(fig, width="stretch")
        st.caption("Windy days (yellow) sit to the right (more traffic) and low "
                   "(less PM2.5): the wind creates the negative link.")
    with right:
        both = demean(daily, ["station_id", "date"])
        fig = px.scatter(both, x="traffic_index", y="pm25_24h",
                         labels={"traffic_index": "traffic vs usual (this station, this day)",
                                 "pm25_24h": "PM2.5 vs usual"},
                         title="Station and day effects removed")
        st.plotly_chart(fig, width="stretch")
        st.caption("What is left is local: more traffic than usual here, on the same "
                   "day as the other stations. No pattern.")

    fig = px.bar(tests, x="analysis", y="r", text=tests["p"].map(lambda p: f"p = {p:.3f}"),
                 title="Correlation of traffic and PM2.5, from raw to strictest")
    fig.update_yaxes(range=[-0.5, 0.5])
    st.plotly_chart(fig, width="stretch")
    st.caption("p-values from permutation tests (shuffling traffic inside stations or "
               "days). Rows 1-2 are 'significant' and wrong: a small p does not protect "
               "against confounding. Effects smaller than about |r| = 0.2 cannot be ruled "
               "out, and the dry season (high PM2.5, calm air) may differ.")