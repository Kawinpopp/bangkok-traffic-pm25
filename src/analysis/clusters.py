"""Road personalities: KMeans on each camera's typical weekday.

Features: gold.camera_profile, weekdays, hours before NIGHT_START_HOUR
(dark hours left out: YOLO undercounts differently per camera).
No scaling: every feature is a traffic index (same unit), and the rush hours,
where cameras differ most, should weigh most. Evidence: notebooks/05.

Run from the project root:
    python -m src.analysis.clusters
"""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from config import CLUSTER_K, CLUSTER_SEED, NIGHT_START_HOUR
from src.lake import connect


def load_features(con):
    profile = con.execute("""
        SELECT camera_id, hour, traffic_index
        FROM gold.camera_profile
        WHERE day_type = 'weekday' AND hour < ?
    """, [NIGHT_START_HOUR]).df()
    X = profile.pivot(index="camera_id", columns="hour", values="traffic_index")
    if X.isna().any().any():
        raise ValueError("Missing weekday profile values; KMeans cannot use NaN.")
    return X


def name_cluster(center: pd.Series):
    morning = center[7] / center[12]                     
    afternoon = center[[15, 16, 17]].max() / center[12]   
    peak_hour = int(center.idxmax())
    if morning > 2 and afternoon > 1.5:
        return "sharp_double_peak"
    if peak_hour >= 15 and center.max() > 2:
        return "evening_surge"
    return "morning_peak" if peak_hour < 12 else "evening_peak"


def cluster_cameras(X: pd.DataFrame, k: int = CLUSTER_K, seed: int = CLUSTER_SEED):
    km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X.to_numpy())
    centers = pd.DataFrame(km.cluster_centers_, columns=X.columns)
    names = {c: name_cluster(centers.loc[c]) for c in centers.index}
    if len(set(names.values())) < k:
        raise ValueError(f"Two clusters got the same name: {names}. "
                         "The data changed; review name_cluster().")

    distance = np.linalg.norm(X.to_numpy() - km.cluster_centers_[km.labels_], axis=1)
    return pd.DataFrame({
        "camera_id": X.index,
        "cluster": km.labels_,
        "personality": [names[c] for c in km.labels_],
        "distance_to_center": distance,
    })


def main():
    con = connect(read_only=True)
    try:
        X = load_features(con)
    finally:
        con.close()

    result = cluster_cameras(X)
    result["k"] = CLUSTER_K
    result["seed"] = CLUSTER_SEED

    con = connect()
    try:
        con.register("result", result)
        con.execute("""
            CREATE OR REPLACE TABLE gold.camera_cluster AS
            SELECT camera_id::INTEGER AS camera_id, cluster::INTEGER AS cluster,
                   personality, distance_to_center,
                   k::INTEGER AS k, seed::INTEGER AS seed
            FROM result
        """)
        con.unregister("result")
    finally:
        con.close()
    print(result.groupby("personality").size().to_string())


if __name__ == "__main__":
    main()