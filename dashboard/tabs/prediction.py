import plotly.express as px
import streamlit as st

from config import NIGHT_START_HOUR
from dashboard.data import query, require

METHOD_NAMES = {
    "always_1": "always 1.0 (normal)",
    "profile": "camera's normal at this hour",
    "hgb": "gradient boosting + weather",
}
EFFECT_RANGE = [-0.15, 0.15] 


def render():
    if not require("gold.prediction_scores", "gold.rain_effect",
                   "gold.rain_effect_by_day", "gold.camera_hourly"):
        return

    # ---- prediction ---------------------------------------------------------
    scores = query("SELECT date, method, mae FROM gold.prediction_scores ORDER BY date, method")
    scores["method"] = scores["method"].map(METHOD_NAMES)
    mean = scores.groupby("method")["mae"].mean()
    profile, hgb = mean[METHOD_NAMES["profile"]], mean[METHOD_NAMES["hgb"]]
    noise = query("""
        SELECT AVG(index_noise) AS noise FROM gold.camera_hourly
        WHERE is_reliable AND hour < ?
    """, (NIGHT_START_HOUR,))["noise"].iloc[0]
    floor = 0.8 * noise

    verdict = ("Adding the weather improves the prediction" if hgb < profile - 0.01
               else "Knowing the weather does not help")
    st.markdown(
        f"**{verdict}: the camera's normal pattern predicts an unseen day with an error "
        f"of {profile:.3f}, gradient boosting with weather {hgb:.3f}.** "
        f"Counting noise alone would give about {floor:.2f}.")

    left, right = st.columns(2)
    with left:
        bars = mean.reindex(list(METHOD_NAMES.values())).rename("mae").reset_index()
        fig = px.bar(bars, x="method", y="mae", text_auto=".3f",
                     title="Mean error on a held-out day (MAE, lower is better)")
        fig.add_hline(y=floor, line_dash="dot", annotation_text="counting-noise floor")
        st.plotly_chart(fig, width="stretch")
    with right:
        fig = px.line(scores, x="date", y="mae", color="method", markers=True,
                      title="Error on each held-out day")
        st.plotly_chart(fig, width="stretch")
    st.caption("Leave-one-day-out: each day is predicted by a model that never saw it "
               "(a random split of hours would leak). With 7 days, a gain of ~0.005 is "
               "noise, so the model was not tuned further. Daylight hours only.")

    # ---- rain ---------------------------------------------------------------
    st.subheader("Does rain change traffic?")
    effect = query("SELECT threshold_mm, rainy_hours, rain_effect "
                   "FROM gold.rain_effect ORDER BY threshold_mm")
    by_day = query("SELECT date, rain_effect FROM gold.rain_effect_by_day ORDER BY date")
    largest = effect["rain_effect"].abs().max()

    verdict = "No clear effect" if largest < 0.05 else "Rain changes traffic"
    st.markdown(
        f"**{verdict}: at every rain threshold, rainy hours differ from dry hours by at "
        f"most {largest:.3f}**, while single days swing between "
        f"{by_day['rain_effect'].min():+.3f} and {by_day['rain_effect'].max():+.3f}.")

    left, right = st.columns(2)
    with left:
        effect["threshold"] = effect["threshold_mm"].map(lambda t: f">= {t:g} mm")
        fig = px.bar(effect, x="threshold", y="rain_effect", text_auto=".3f",
                     hover_data=["rainy_hours"],
                     title="Rainy minus dry hours (time of day removed)")
        fig.update_yaxes(range=EFFECT_RANGE)
        st.plotly_chart(fig, width="stretch")
    with right:
        fig = px.bar(by_day, x="date", y="rain_effect", text_auto=".3f",
                     title="The same effect on each day (rain >= 0.5 mm)")
        fig.update_yaxes(range=EFFECT_RANGE)
        st.plotly_chart(fig, width="stretch")
    st.caption("Not 'rain has no effect': an effect smaller than ~7% of normal cannot be "
               "seen in one week. Rain may also hide vehicles from YOLO (drops on the "
               "lens, dark sky), and rain comes from a weather model on a ~10 km grid.")