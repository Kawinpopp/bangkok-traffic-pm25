import os
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from config import LAKE_CATALOG
from src.analysis.maps import pulse_data
from src.lake import connect

SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshot"
PIPELINE_HINT = "Run `python -m src.pipeline` first (see README)."

def source():
    if os.environ.get("DASHBOARD_SOURCE") == "snapshot" or not LAKE_CATALOG.exists():
        return "snapshot"
    return "lake"

def open_data():
    if source() == "lake":
        return connect(read_only=True)
    con = duckdb.connect() 
    for path in sorted(SNAPSHOT_DIR.glob("*.parquet")):
        schema, table = path.stem.split(".", 1)  
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        con.execute(f"CREATE VIEW {schema}.{table} AS "
                    f"SELECT * FROM read_parquet('{path.as_posix()}')")
    return con

@st.cache_data(ttl=600)
def query(sql: str, params: tuple = ()):
    con = open_data()
    try:
        return con.execute(sql, list(params)).df()
    finally:
        con.close()

@st.cache_data(ttl=600)
def existing_tables():
    try:
        con = open_data()
    except Exception:  # no lake and no snapshot
        return set()
    try:
        rows = con.execute("""
            SELECT table_schema || '.' || table_name
            FROM information_schema.tables
            WHERE table_schema IN ('silver', 'gold')
        """).fetchall()
    finally:
        con.close()
    return {r[0] for r in rows}

def require(*tables: str):
    missing = [t for t in tables if t not in existing_tables()]
    if missing:
        st.warning(f"Missing tables: {', '.join(missing)}. {PIPELINE_HINT}")
        return False
    return True

@st.cache_data(ttl=600)
def pulse(day_type: str):
    con = open_data()
    try:
        return pulse_data(day_type, con)
    finally:
        con.close()