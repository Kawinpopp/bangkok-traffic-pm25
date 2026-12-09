"""Can time and weather predict traffic? Does rain change it?

Evaluation: leave-one-day-out (hours of one day share information, so a
random split would leak). Every method is scored by the same function.
Rain: residual = traffic_index - out-of-fold profile (camera x hour x day
type), so the time of day is already removed; rainy vs dry hours are
compared at several thresholds (sensitivity check). Evidence: notebooks/06.

Run from the project root:
    python -m src.analysis.predict
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error

from config import NIGHT_START_HOUR
from src.lake import connect

FEATURES = ["camera_id", "hour", "is_weekend", "rain_mm", "temp_c", "humidity_pct"]
RAIN_THRESHOLDS_MM = (0.1, 0.5, 1.0, 3.0)


def load_data(con):
    """Reliable daytime camera-hours (dark hours left out: YOLO undercounts)."""
    data = con.execute("""
        SELECT camera_id, date, weekday, hour, traffic_index,
               rain_mm, temp_c, humidity_pct
        FROM gold.camera_hourly
        WHERE is_reliable AND hour < ?
        ORDER BY camera_id, date, hour
    """, [NIGHT_START_HOUR]).df()
    data["is_weekend"] = (data["weekday"] >= 6).astype(int)
    return data


# ---- methods: predict(train, test) -> array for test ----------------------

def predict_always_1(train, test):
    return np.ones(len(test))


def predict_profile(train, test):
    """Mean of the same camera, hour and day type on the training days only."""
    keys = ["camera_id", "hour", "is_weekend"]
    profile = train.groupby(keys)["traffic_index"].mean().rename("pred")
    pred = test.join(profile, on=keys)["pred"]
    return pred.fillna(train["traffic_index"].mean()).to_numpy()


def predict_hgb(train, test):
    """Gradient boosting on camera (as a category), time and weather."""
    cameras = sorted(set(train["camera_id"]) | set(test["camera_id"]))

    def features(df):
        X = df[FEATURES].copy()
        X["camera_id"] = pd.Categorical(X["camera_id"], categories=cameras)
        return X

    model = HistGradientBoostingRegressor(categorical_features="from_dtype", random_state=0)
    model.fit(features(train), train["traffic_index"])
    return model.predict(features(test))


METHODS = {"always_1": predict_always_1, "profile": predict_profile, "hgb": predict_hgb}


# ---- evaluation -----------------------------------------------------------

def split_by_day(data):
    for day in sorted(data["date"].unique()):
        yield day, data[data["date"] != day], data[data["date"] == day]


def leave_one_day_out(data, predict):
    """MAE on each held-out day."""
    return pd.Series({day: mean_absolute_error(test["traffic_index"], predict(train, test))
                      for day, train, test in split_by_day(data)})


def out_of_fold(data, predict):
    """A prediction for every row from a model that never saw that row's day."""
    return pd.concat([pd.Series(predict(train, test), index=test.index)
                      for _, train, test in split_by_day(data)])


def rain_effect(data):
    """Mean residual in rainy minus dry hours, for each rain threshold."""
    rows = []
    for threshold in RAIN_THRESHOLDS_MM:
        rain = data["rain_mm"] >= threshold
        rows.append({"threshold_mm": threshold,
                     "rainy_hours": int(rain.sum()),
                     "rain_effect": data.loc[rain, "residual"].mean()
                                    - data.loc[~rain, "residual"].mean()})
    return pd.DataFrame(rows)


def rain_effect_by_day(data, threshold: float = 0.5):
    """Same effect, one value per day: does it hold on every day?"""
    means = (data.assign(rain=data["rain_mm"] >= threshold)
                 .groupby(["date", "rain"])["residual"].mean().unstack())
    return (means[True] - means[False]).rename("rain_effect").reset_index()


# ---- run ------------------------------------------------------------------

def save(con, name: str, df: pd.DataFrame):
    con.register("df", df)
    try:
        con.execute(f"CREATE OR REPLACE TABLE gold.{name} AS SELECT * FROM df")
    finally:
        con.unregister("df")


def main():
    con = connect(read_only=True)
    try:
        data = load_data(con)
    finally:
        con.close()

    scores = pd.DataFrame({name: leave_one_day_out(data, f) for name, f in METHODS.items()})
    scores_long = (scores.rename_axis("date").reset_index()
                         .melt(id_vars="date", var_name="method", value_name="mae"))

    data["residual"] = data["traffic_index"] - out_of_fold(data, predict_profile)
    effect = rain_effect(data)
    by_day = rain_effect_by_day(data)

    con = connect()
    try:
        save(con, "prediction_scores", scores_long)
        save(con, "rain_effect", effect)
        save(con, "rain_effect_by_day", by_day)
    finally:
        con.close()

    print("Mean MAE (leave-one-day-out):")
    print(scores.mean().round(3).to_string())
    print("\nRain effect by threshold:")
    print(effect.round(3).to_string(index=False))


if __name__ == "__main__":
    main()