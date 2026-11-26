# Loads the clean tables into SQLite (data/medicare.db)
import sqlite3
from datetime import date

import polars as pl

from .config import DB_PATH

SQL_TYPES = {pl.Utf8: "TEXT", pl.Int64: "INTEGER", pl.Int32: "INTEGER", pl.Int8: "INTEGER",
             pl.Float64: "REAL", pl.Boolean: "INTEGER", pl.Date: "TEXT"}

INDEXES = [
    "CREATE INDEX idx_claims_patient ON fact_claims(patient_id)",
    "CREATE INDEX idx_claims_month ON fact_claims(claim_month)",
    "CREATE INDEX idx_rx_patient ON fact_rx(patient_id)",
    "CREATE INDEX idx_rx_drug ON fact_rx(drug_code)",
]


def _py(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return int(value)
    return value


def load_all(tables: dict[str, pl.DataFrame]) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        for name, df in tables.items():
            cols = ", ".join(f'"{c}" {SQL_TYPES.get(t, "TEXT")}' for c, t in df.schema.items())
            pk = {"dim_beneficiary": "patient_id", "fact_claims": "claim_id", "fact_rx": "rx_id"}[name]
            con.execute(f'CREATE TABLE {name} ({cols}, PRIMARY KEY ("{pk}"))')
            marks = ", ".join("?" * df.width)
            con.executemany(f"INSERT INTO {name} VALUES ({marks})",
                            ([_py(v) for v in row] for row in df.iter_rows()))
        for stmt in INDEXES:
            con.execute(stmt)
