"""Class dataset: cctv_info.scv -> broze.cameras"""
from config import CCTV_INFO_CSV
from src.lake import connect

def main():
    if not CCTV_INFO_CSV.exists():
        raise FileNotFoundError(
            F"{CCTV_INFO_CSV} not found. Download file in README first."
        )

    con = connect()
    con.execute(f"""
        CREATE OR REPLACE TABLE bronze.cameras AS
        SELECT *,
               '{CCTV_INFO_CSV.name}' AS source_file,
               current_timestamp     AS ingested_at
        FROM read_csv('{CCTV_INFO_CSV.as_posix()}', all_varchar = true)
    """)
    n = con.execute("SELECT COUNT(*) FROM bronze.cameras").fetchall()[0][0]
    print(f"Loaded {n} cameras into bronze.cameras")

if __name__ == "__main__":
    main()