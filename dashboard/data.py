import pandas as pd
import streamlit as st

from src.lake import connect

PIPELINE_HINT = "Run `python -m src.pipeline` first (see README)."


@st.cache_data(ttl=600)
def query(sql: str, params: tuple = ()):
    """Run one SELECT; the lake is opened read-only and closed at once,
    so the pipeline can still write while the dashboard is open."""
    con = connect(read_only=True)
    try:
        return con.execute(sql, list(params)).df()
    finally:
        con.close()


@st.cache_data(ttl=600)
def existing_tables():
    try:
        con = connect(read_only=True)
    except Exception:          # no lake at all yet
        return set()
    try:
        rows = con.execute("""
            SELECT table_schema || '.' || table_name
            FROM information_schema.tables
            WHERE table_catalog = 'lake'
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