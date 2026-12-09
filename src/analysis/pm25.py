"""Does traffic around a station raise its daily PM2.5?

Unit: station x day (gold.station_daily). traffic_index is relative to each
camera's normal, so only "more traffic than usual HERE" can be tested,
not "busy areas vs quiet areas".
Four analyses, each stricter: raw; within station; within station with wind
removed; within station and day (removes everything city-wide on that day).
p-values: shuffle traffic inside the groups the analysis keeps.
Evidence: notebooks/07_pm25_traffic.ipynb.

Run from the project root:
    python -m src.analysis.pm25
"""
import numpy as np
import pandas as pd

from src.lake import connect

COLS = ["pm25_24h", "traffic_index", "wind_kmh"]
N_PERMUTATIONS = 2000


def demean(df: pd.DataFrame, groups: list, rounds: int = 20):
    """Remove the mean of each group. Alternating rounds make two groupings
    (station and day) work on an almost-balanced table."""
    out = df[COLS].copy()
    for _ in range(rounds):
        for g in groups:
            out = out - out.groupby(df[g]).transform("mean")
    return out


def without(y: pd.Series, x: pd.Series):
    """Part of y that a straight line in x does not explain."""
    slope, intercept = np.polyfit(x, y, 1)
    return y - (slope * x + intercept)


def permutation_test(x, y, groups, rng, n: int = N_PERMUTATIONS):
    """Correlation and two-sided p: shuffle x inside each group, keep y."""
    observed = np.corrcoef(x, y)[0, 1]
    hits = 0
    for _ in range(n):
        shuffled = x.groupby(groups).transform(lambda s: rng.permutation(s.to_numpy()))
        hits += abs(np.corrcoef(shuffled, y)[0, 1]) >= abs(observed)
    return observed, (hits + 1) / (n + 1)


def run_tests(daily: pd.DataFrame, seed: int = 0):
    rng = np.random.default_rng(seed)
    station = demean(daily, ["station_id"])
    both = demean(daily, ["station_id", "date"])
    one_group = pd.Series(0, index=daily.index)
    analyses = {
        "1 raw": (daily["traffic_index"], daily["pm25_24h"], one_group),
        "2 within station": (station["traffic_index"], station["pm25_24h"],
                             daily["station_id"]),
        "3 within station, wind removed": (
            without(station["traffic_index"], station["wind_kmh"]),
            without(station["pm25_24h"], station["wind_kmh"]), daily["station_id"]),
        "4 within station and day": (both["traffic_index"], both["pm25_24h"],
                                     daily["date"]),
    }
    rows = [(name, *permutation_test(x, y, g, rng)) for name, (x, y, g) in analyses.items()]
    result = pd.DataFrame(rows, columns=["analysis", "r", "p"])
    result["station_days"] = len(daily)
    result["stations"] = daily["station_id"].nunique()
    return result


def main():
    con = connect(read_only=True)
    try:
        daily = con.execute("SELECT * FROM gold.station_daily ORDER BY station_id, date").df()
    finally:
        con.close()

    tests = run_tests(daily)

    con = connect()
    try:
        con.register("tests", tests)
        con.execute("CREATE OR REPLACE TABLE gold.pm25_traffic_tests AS SELECT * FROM tests")
        con.unregister("tests")
    finally:
        con.close()
    print(tests.round(3).to_string(index=False))


if __name__ == "__main__":
    main()