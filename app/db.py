"""SQLite helpers: loading CSVs, reading the schema and running read-only queries."""
import os
import re
import sqlite3
from pathlib import Path

import pandas as pd

SAMPLE_CSV = Path(__file__).resolve().parent.parent / "data" / "sample_sales.csv"


def get_db_path() -> str:
    return os.getenv("DB_PATH", "data/app.db")


def _connect(read_only: bool = False) -> sqlite3.Connection:
    path = get_db_path()
    if read_only:
        return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(path)


def snake_case(name: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip()).strip("_").lower()
    if not name:
        name = "col"
    if name[0].isdigit():
        name = f"c_{name}"
    return name


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Tidy column names, drop empty rows/columns and duplicate rows."""
    df = df.copy()
    df.columns = [snake_case(c) for c in df.columns]
    # make duplicated column names unique
    seen: dict[str, int] = {}
    cols = []
    for c in df.columns:
        seen[c] = seen.get(c, 0) + 1
        cols.append(c if seen[c] == 1 else f"{c}_{seen[c]}")
    df.columns = cols
    df = df.dropna(how="all").dropna(axis=1, how="all").drop_duplicates()
    for col in df.columns:
        if df[col].dtype == object:
            parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.9 and df[col].astype(str).str.contains(r"\d{4}").mean() > 0.9:
                df[col] = parsed.dt.strftime("%Y-%m-%d")
    return df


def load_dataframe(df: pd.DataFrame, table: str) -> dict:
    table = snake_case(table)
    df = clean_dataframe(df)
    with _connect() as conn:
        df.to_sql(table, conn, if_exists="replace", index=False)
    return {"table": table, "rows": len(df), "columns": list(df.columns)}


def load_csv(path_or_buffer, table: str) -> dict:
    return load_dataframe(pd.read_csv(path_or_buffer), table)


def list_tables() -> list[str]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    return [r[0] for r in rows]


def get_schema() -> dict[str, list[dict]]:
    schema: dict[str, list[dict]] = {}
    with _connect() as conn:
        for table in list_tables():
            info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
            schema[table] = [{"name": r[1], "type": r[2]} for r in info]
    return schema


def schema_text() -> str:
    """Schema as plain text for the LLM prompt, including a few sample rows."""
    parts = []
    with _connect() as conn:
        for table, cols in get_schema().items():
            col_text = ", ".join(f'{c["name"]} ({c["type"] or "TEXT"})' for c in cols)
            parts.append(f"Table {table}: {col_text}")
            sample = pd.read_sql_query(f'SELECT * FROM "{table}" LIMIT 3', conn)
            parts.append("Sample rows:\n" + sample.to_string(index=False))
    return "\n".join(parts)


def run_query(sql: str, limit: int = 500) -> pd.DataFrame:
    """Run a query on a READ-ONLY connection (second layer of defence after the guard)."""
    with _connect(read_only=True) as conn:
        df = pd.read_sql_query(sql, conn)
    return df.head(limit)


def init_db() -> None:
    """Load the bundled sample dataset if the database is empty."""
    if not Path(get_db_path()).exists() or not list_tables():
        if SAMPLE_CSV.exists():
            load_csv(SAMPLE_CSV, "sales")
