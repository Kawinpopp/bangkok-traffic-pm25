"""Distances on the Earth's surface from latitude/longitude."""
import numpy as np
import pandas as pd

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def nearest(points: pd.DataFrame, targets: pd.DataFrame, target_id: str):
    """
    Returns `points` with two new columns: `nearest_<target_id>` and `nearest_km`.
    """
    d = haversine_km(
        points["lat"].to_numpy()[:, None], points["lon"].to_numpy()[:, None],
        targets["lat"].to_numpy()[None, :], targets["lon"].to_numpy()[None, :],
    )
    idx = d.argmin(axis=1)
    out = points.copy()
    out[f"nearest_{target_id}"] = targets[target_id].to_numpy()[idx]
    out["nearest_km"] = d[np.arange(len(points)), idx].round(2)
    return out