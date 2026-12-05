"""Class dataset: list every image in the zip -> bronze.cctv_images.

File name format: <camera_id>_<location>_<detail>_<YYYYMMDD>_<HHMMSS>.jpg
"""
import zipfile
from pathlib import PurePosixPath

import pandas as pd

from config import CCTV_ZIP
from src.lake import connect

def parse_entry(info: zipfile.ZipInfo):
    """Split one zip entry into text parts. Unparsable names keep empty parts."""
    path = PurePosixPath(info.filename)
    tokens = path.stem.split("_")
    ok = path.suffix.lower() == ".jpg" and len(tokens) >= 3
    return {
        "zip_path": info.filename,
        "folder_camera_id": path.parent.name,
        "file_camera_id": tokens[0] if ok else None,   
        "date_text": tokens[-2] if ok else None,       
        "time_text": tokens[-1] if ok else None,
        "file_size": str(info.file_size),
    }

def main():
    if not CCTV_ZIP.exists():
        raise FileNotFoundError(f"{CCTV_ZIP} not found. Download it first (see README).")

    with zipfile.ZipFile(CCTV_ZIP) as z:
        rows = [parse_entry(i) for i in z.infolist() if not i.is_dir()]
    df = pd.DataFrame(rows).astype("string")

    con = connect()
    con.register("new_rows", df)
    con.execute(f"""
        CREATE OR REPLACE TABLE bronze.cctv_images AS
        SELECT *,
               '{CCTV_ZIP.name}' AS source_file,
               current_timestamp AS ingested_at
        FROM new_rows
    """)
    con.unregister("new_rows")

    bad = df["date_text"].isna().sum()
    print(f"Indexed {len(df)} files into bronze.cctv_images ({bad} could not be parsed)")


if __name__ == "__main__":
    main()