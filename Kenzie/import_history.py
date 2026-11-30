"""Import all historical Excel files (RIVM PM10/PM2.5 + KNMI weather) into the oasis database.

* All RIVM PM files (any year) go into ONE table: raw_pm_hourly
  (only RIVM stations, codes starting with NL10, to keep it small and fast).
  Duplicate files or overlapping rows are skipped automatically.
* The KNMI file goes into raw_knmi_eindhoven_hourly_2016_2026 (as before).

Setup (once):   pip install pandas openpyxl pymysql
Run:            put this file in the same folder as the .xlsx files, then: python import_history.py
Reading big Excel files is slow: expect about 1-2 minutes per file.
"""
from pathlib import Path
import getpass
import re

import pandas as pd
import pymysql

FOLDER = Path(__file__).parent
DB_USER = "root"
DB_HOST = "localhost"
DB_NAME = "oasis"
BATCH = 1000

PM_TABLE = "raw_pm_hourly"
STATION_PREFIX = "NL10"   # RIVM stations only. Use "" to keep every station in the Netherlands.
PM_COLUMNS = [
    "measurement_location_id", "component", "measurement_duration",
    "start_date_time_utc_01_00", "end_date_time_utc_01_00", "value",
]


def safe_name(text: str, prefix: str = "") -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", str(text)).strip("_").lower() or "column"
    return (prefix + name)[:64]


def clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    seen = {}
    cols = []
    for col in df.columns:
        base = safe_name(col)[:60]
        n = seen.get(base, 0)
        seen[base] = n + 1
        cols.append(base if n == 0 else f"{base}_{n}")
    df.columns = cols
    return df


def read_data_sheet(file: Path) -> pd.DataFrame:
    """Read the biggest sheet of the workbook (the data, not the 'About' sheet)."""
    sheets = pd.read_excel(file, sheet_name=None)
    sheet_name, df = max(sheets.items(), key=lambda kv: len(kv[1]))
    print(f"\n{file.name}: sheets {list(sheets)} -> using '{sheet_name}'")
    return clean_columns(df.dropna(how="all"))


def to_python(value):
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if hasattr(value, "item"):
        return value.item()
    return value


def mysql_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "TINYINT(1)"
    if pd.api.types.is_integer_dtype(series):
        return "BIGINT"
    if pd.api.types.is_float_dtype(series):
        return "DOUBLE"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "DATETIME"
    return "TEXT"


def create_pm_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS `{PM_TABLE}`")
        cur.execute(f"""
            CREATE TABLE `{PM_TABLE}` (
              `station_id`  VARCHAR(20) NOT NULL,
              `component`   VARCHAR(10) NOT NULL,
              `start_utc1`  DATETIME    NOT NULL,   -- start of the hour, UTC+01:00 (as in the files)
              `end_utc1`    DATETIME    NOT NULL,   -- end of the hour, UTC+01:00
              `value`       DOUBLE      NULL,       -- µg/m³
              `source_file` VARCHAR(100) NOT NULL,
              PRIMARY KEY (`station_id`, `component`, `end_utc1`)
            ) ENGINE=InnoDB
        """)
    conn.commit()


def import_pm_file(conn, file: Path, df: pd.DataFrame) -> None:
    df = df[PM_COLUMNS].copy()
    df = df[df["measurement_duration"].astype(str).str.lower() == "hour"]
    if STATION_PREFIX:
        df = df[df["measurement_location_id"].astype(str).str.startswith(STATION_PREFIX)]
    df["start_date_time_utc_01_00"] = pd.to_datetime(df["start_date_time_utc_01_00"], errors="coerce")
    df["end_date_time_utc_01_00"] = pd.to_datetime(df["end_date_time_utc_01_00"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["start_date_time_utc_01_00", "end_date_time_utc_01_00"])

    rows = [
        (str(r.measurement_location_id), str(r.component),
         to_python(r.start_date_time_utc_01_00), to_python(r.end_date_time_utc_01_00),
         to_python(r.value), file.name)
        for r in df.itertuples(index=False)
    ]
    sql = (f"INSERT IGNORE INTO `{PM_TABLE}` "
           "(station_id, component, start_utc1, end_utc1, value, source_file) "
           "VALUES (%s, %s, %s, %s, %s, %s)")
    with conn.cursor() as cur:
        for i in range(0, len(rows), BATCH):
            cur.executemany(sql, rows[i:i + BATCH])
    conn.commit()

    years = sorted(df["start_date_time_utc_01_00"].dt.year.unique().tolist())
    components = sorted(df["component"].astype(str).unique().tolist())
    print(f"  -> {len(rows)} rows from {df['measurement_location_id'].nunique()} stations, "
          f"components {components}, years {years}")


def import_raw_file(conn, file: Path, df: pd.DataFrame) -> None:
    """Any other file (e.g. KNMI): load as-is into its own raw_ table."""
    table = safe_name(file.stem, prefix="raw_")
    columns_sql = ", ".join(f"`{c}` {mysql_type(df[c])} NULL" for c in df.columns)
    placeholders = ", ".join(["%s"] * len(df.columns))
    col_list = ", ".join(f"`{c}`" for c in df.columns)
    rows = [tuple(to_python(v) for v in row) for row in df.itertuples(index=False)]
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS `{table}`")
        cur.execute(f"CREATE TABLE `{table}` ({columns_sql}) ENGINE=InnoDB")
        sql = f"INSERT INTO `{table}` ({col_list}) VALUES ({placeholders})"
        for i in range(0, len(rows), BATCH):
            cur.executemany(sql, rows[i:i + BATCH])
    conn.commit()
    print(f"  -> table `{table}`: {len(rows)} rows")


def main() -> None:
    files = sorted(FOLDER.glob("*.xlsx"))
    if not files:
        print("No .xlsx files found in", FOLDER)
        return

    conn = pymysql.connect(host=DB_HOST, user=DB_USER,
                           password=getpass.getpass("MySQL password: "),
                           database=DB_NAME, charset="utf8mb4")
    try:
        create_pm_table(conn)
        for file in files:
            if file.name.startswith("~$"):        # Excel lock files
                continue
            df = read_data_sheet(file)
            if all(c in df.columns for c in PM_COLUMNS):
                import_pm_file(conn, file, df)
            elif "knmi" in file.name.lower():
                import_raw_file(conn, file, df)
            else:
                print("  -> SKIPPED: unknown layout. Columns:", ", ".join(df.columns))

        with conn.cursor() as cur:
            cur.execute(f"SELECT component, YEAR(start_utc1), COUNT(*) FROM `{PM_TABLE}` "
                        "GROUP BY component, YEAR(start_utc1) ORDER BY 1, 2")
            print(f"\nRows in {PM_TABLE} per component and year:")
            for component, year, count in cur.fetchall():
                print(f"  {component:6} {year}: {count}")
    finally:
        conn.close()

    print("\nDone. Next: run history_to_reading.sql in MySQL Workbench.")


if __name__ == "__main__":
    main()