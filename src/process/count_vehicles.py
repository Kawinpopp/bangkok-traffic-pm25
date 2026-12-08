"""YOLO: count vehicles in CCTV images -> bronze.vehicle_counts.

Images are read straight from the zip (no extraction). Settings (model,
image size, per-class thresholds) live in config.py; see docs/data_notes.md
for how they were chosen.
"""
import argparse
import hashlib
import io
import json
import time
import zipfile

import numpy as np
import pandas as pd
from PIL import Image

from config import (CCTV_ZIP, CLASS_CONF, VEHICLE_CLASSES, YOLO_BATCH, YOLO_IMGSZ,
                    YOLO_MODEL, YOLO_SAVE_EVERY)
from src.lake import connect

# YOLO returns every box at or above the LOWEST threshold;
# count_boxes() then applies each vehicle type's own threshold.
MIN_CONF = min(CLASS_CONF.values())

# Settings stored on every row, so results from different settings never mix silently
SETTINGS = {"model": YOLO_MODEL, "imgsz": YOLO_IMGSZ,
            "class_conf": json.dumps(CLASS_CONF, sort_keys=True)}

COLUMNS = ["zip_path", "camera_id", "car", "motorcycle", "bus", "truck",
           "mean_brightness", "md5", "error", "model", "imgsz", "class_conf"]

def read_image(z, path: str):
    data = z.read(path)
    info = {"zip_path": path, "md5": hashlib.md5(data).hexdigest()}
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as ex:   # one broken file must not stop 61,000 images
        return None, {**info, "error": f"unreadable: {ex}"}
    grey = np.asarray(img.convert("L"), dtype=np.float32)
    return img, {**info, "mean_brightness": float(grey.mean()), "error": None}


def count_boxes(result):
    counts = {name: 0 for name in VEHICLE_CLASSES.values()}
    for cls, conf in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist()):
        name = VEHICLE_CLASSES.get(int(cls))
        if name is not None and conf >= CLASS_CONF[name]:
            counts[name] += 1
    return counts

def ensure_table(con) -> None:
    con.execute("""
        CREATE TABLE IF NOT EXISTS bronze.vehicle_counts (
            zip_path VARCHAR, camera_id VARCHAR,
            car INTEGER, motorcycle INTEGER, bus INTEGER, truck INTEGER,
            mean_brightness DOUBLE, md5 VARCHAR, error VARCHAR,
            model VARCHAR, imgsz INTEGER, class_conf VARCHAR,
            processed_at TIMESTAMPTZ
        )
    """)


def images_to_do(sample_every: int, limit: int | None) -> pd.DataFrame:
    """Images not counted yet. sample_every=3 keeps every 3rd image of each camera."""
    con = connect()
    try:
        ensure_table(con)
        old = con.execute("""
            SELECT DISTINCT model, imgsz, class_conf FROM bronze.vehicle_counts
        """).fetchall()
        current = (SETTINGS["model"], SETTINGS["imgsz"], SETTINGS["class_conf"])
        if any(row != current for row in old):
            raise RuntimeError(
                "bronze.vehicle_counts has rows counted with other settings "
                f"{old}. To recount with the new settings, first run:\n"
                "  python -c \"from src.lake import connect; "
                "connect().execute('DROP TABLE bronze.vehicle_counts')\"")
        todo = con.sql(f"""
            WITH ordered AS (
                SELECT zip_path, folder_camera_id AS camera_id,
                       ROW_NUMBER() OVER (PARTITION BY folder_camera_id
                                          ORDER BY date_text, time_text) - 1 AS n
                FROM bronze.cctv_images
                WHERE date_text IS NOT NULL
            )
            SELECT zip_path, camera_id FROM ordered
            WHERE n % {int(sample_every)} = 0
              AND zip_path NOT IN (SELECT zip_path FROM bronze.vehicle_counts)
            ORDER BY camera_id, zip_path
        """).df()
    finally:
        con.close()
    return todo if limit is None else todo.head(limit)


def save(rows: list[dict]):
    """Append results. Opens the lake only for the moment it writes."""
    if not rows:
        return
    df = pd.DataFrame(rows, columns=COLUMNS)
    # broken images have no counts: nullable types turn them into NULL, not NaN
    df = df.astype({"car": "Int64", "motorcycle": "Int64", "bus": "Int64",
                    "truck": "Int64", "imgsz": "Int64", "mean_brightness": "Float64"})
    con = connect()
    try:
        con.register("new_rows", df)
        con.execute("INSERT INTO bronze.vehicle_counts SELECT *, current_timestamp FROM new_rows")
        con.unregister("new_rows")
    finally:
        con.close()

def main(sample_every: int = 1, limit: int | None = None):
    if not CCTV_ZIP.exists():
        raise FileNotFoundError(f"{CCTV_ZIP} not found. Download it first (see README).")

    todo = images_to_do(sample_every, limit)
    if todo.empty:
        print("All images already counted.")
        return

    import torch                  
    from ultralytics import YOLO
    device = 0 if torch.cuda.is_available() else "cpu"
    if device == 0:
        print(f"  device: {torch.cuda.get_device_name(0)}")
    else:
        print("  device: CPU (no CUDA GPU found). This is slow; "
              "consider --sample-every 3, or see README for GPU setup.")
    print(f"  {len(todo)} images to count with {YOLO_MODEL} "
          f"(sample_every={sample_every}). Safe to stop with Ctrl+C and run again.")

    model = YOLO(YOLO_MODEL)
    buffer, done, started = [], 0, time.time()
    records = list(todo.itertuples(index=False))

    with zipfile.ZipFile(CCTV_ZIP) as z:
        for i in range(0, len(records), YOLO_BATCH):
            batch = records[i:i + YOLO_BATCH]
            images, infos = [], []
            for rec in batch:
                img, info = read_image(z, rec.zip_path)
                info.update(camera_id=rec.camera_id, **SETTINGS)
                if img is None:
                    buffer.append(info)        
                else:
                    images.append(img)
                    infos.append(info)

            if images:
                results = model.predict(images, conf=MIN_CONF, imgsz=YOLO_IMGSZ,
                                        classes=list(VEHICLE_CLASSES), device=device,
                                        verbose=False)
                for info, result in zip(infos, results):
                    buffer.append({**info, **count_boxes(result)})

            done += len(batch)
            if len(buffer) >= YOLO_SAVE_EVERY:
                save(buffer)
                buffer = []
            if done % (YOLO_BATCH * 25) < YOLO_BATCH or done == len(records):
                rate = done / max(time.time() - started, 1e-9)
                left_min = (len(records) - done) / max(rate, 1e-9) / 60
                print(f"  {done}/{len(records)} images, {rate:.1f} img/s, about {left_min:.0f} min left")

    save(buffer)
    print(f"Counted {done} images into bronze.vehicle_counts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Count vehicles in the CCTV images with YOLO")
    parser.add_argument("--sample-every", type=int, default=1,
                        help="count only every Nth image per camera (3 = about every 30 min)")
    parser.add_argument("--limit", type=int, default=None, help="stop after N images (testing)")
    args = parser.parse_args()
    main(sample_every=args.sample_every, limit=args.limit)