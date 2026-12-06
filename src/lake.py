"""Connect to the project's Ducklake."""
from pathlib import Path

import duckdb

from config import LAKE_CATALOG, LAKE_DATA_PATH, LAKE_DIR, LAYERS

def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """
    read_only=False (scripts): creates the lake and schemas if missing.
    read_only=True (dashboard): never writes; the lake must already exist.
    """
    if not Path("src").is_dir():
        raise RuntimeError("Run this from the project root folder (the one containing src/).")

    con = duckdb.connect()
    if read_only:
        if not LAKE_CATALOG.exists():
            raise FileNotFoundError("Lake not found. Run the collect scripts first (see README).")
        con.execute(f"ATTACH 'ducklake:{LAKE_CATALOG.as_posix()}' AS lake (READ_ONLY)")
        con.execute("USE lake")
        return con

    LAKE_DIR.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{LAKE_CATALOG.as_posix()}' AS lake "
        f"(DATA_PATH '{LAKE_DATA_PATH.as_posix()}/')"
    )
    con.execute("USE lake")
    for layer in LAYERS:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
    return con


if __name__ == "__main__":
    con = connect()
    print("Lake ready. Schemas:")
    print(con.sql("""
        SELECT schema_name FROM information_schema.schemata
        WHERE catalog_name = 'lake' ORDER BY schema_name
    """))