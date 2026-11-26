# Data quality checks.
# Each check returns the rows that fail it. If a critical check fails, those rows
# are saved to data/quarantine/ and left out of the database.
# Results of all checks go to outputs/data_quality_report.csv
from dataclasses import dataclass
from typing import Callable

import polars as pl

from .config import QUARANTINE_DIR


@dataclass
class Check:
    table: str
    name: str
    critical: bool  # if True, failing rows get quarantined
    failing_rows: Callable[[dict[str, pl.DataFrame]], pl.DataFrame]


def _duplicates(df: pl.DataFrame, key: str) -> pl.DataFrame:
    return df.filter(pl.col(key).is_duplicated())


def _orphans(df: pl.DataFrame, bene: pl.DataFrame) -> pl.DataFrame:
    return df.join(bene.select("patient_id"), on="patient_id", how="anti")


CHECKS = [
    # Beneficiaries
    Check("dim_beneficiary", "missing patient_id", True,
          lambda t: t["dim_beneficiary"].filter(pl.col("patient_id").is_null())),
    Check("dim_beneficiary", "unparseable birth date", False,
          lambda t: t["dim_beneficiary"].filter(pl.col("birth_date").is_null())),
    Check("dim_beneficiary", "age outside 0-110", False,
          lambda t: t["dim_beneficiary"].filter(~pl.col("age").is_between(0, 110))),
    # Claims
    Check("fact_claims", "duplicate claim rows", True,
          lambda t: t["fact_claims"].filter(pl.col("duplicate_rows") > 0)),
    Check("fact_claims", "duplicate claim_id", True,
          lambda t: _duplicates(t["fact_claims"], "claim_id")),
    Check("fact_claims", "negative payment", True,
          lambda t: t["fact_claims"].filter(pl.col("payment_amount") < 0)),
    Check("fact_claims", "end date before start date", True,
          lambda t: t["fact_claims"].filter(pl.col("claim_thru_date") < pl.col("claim_from_date"))),
    Check("fact_claims", "missing claim start date", True,
          lambda t: t["fact_claims"].filter(pl.col("claim_from_date").is_null())),
    Check("fact_claims", "patient not in beneficiary file", True,
          lambda t: _orphans(t["fact_claims"], t["dim_beneficiary"])),
    Check("fact_claims", "inpatient stay over 365 days", False,
          lambda t: t["fact_claims"].filter((pl.col("claim_type") == "inpatient")
                                            & (pl.col("claim_days") > 365))),
    # Prescriptions
    Check("fact_rx", "duplicate rx_id", True,
          lambda t: _duplicates(t["fact_rx"], "rx_id")),
    Check("fact_rx", "non-positive days supply", True,
          lambda t: t["fact_rx"].filter(pl.col("days_supply") <= 0)),
    Check("fact_rx", "negative drug cost", True,
          lambda t: t["fact_rx"].filter(pl.col("total_cost") < 0)),
    Check("fact_rx", "patient paid more than total cost", False,
          lambda t: t["fact_rx"].filter(pl.col("patient_paid") > pl.col("total_cost"))),
    Check("fact_rx", "patient not in beneficiary file", True,
          lambda t: _orphans(t["fact_rx"], t["dim_beneficiary"])),
]

KEYS = {"dim_beneficiary": "patient_id", "fact_claims": "claim_id", "fact_rx": "rx_id"}


def run_checks(tables: dict[str, pl.DataFrame]) -> tuple[dict[str, pl.DataFrame], pl.DataFrame]:
    report, bad = [], {name: [] for name in tables}
    for check in CHECKS:
        failing = check.failing_rows(tables)
        total = tables[check.table].height
        report.append({
            "table": check.table,
            "check": check.name,
            "severity": "critical" if check.critical else "warning",
            "rows_checked": total,
            "rows_failed": failing.height,
            "pct_failed": round(100 * failing.height / total, 3) if total else 0.0,
            "status": "PASS" if failing.height == 0 else ("QUARANTINED" if check.critical else "WARN"),
        })
        if check.critical and failing.height:
            bad[check.table].append(failing.with_columns(pl.lit(check.name).alias("dq_reason")))

    clean = {}
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        if bad[name]:
            quarantined = pl.concat(bad[name], how="diagonal_relaxed")
            quarantined.write_csv(QUARANTINE_DIR / f"{name}_quarantine.csv")
            # remove by key so both copies of a duplicate get removed
            df = df.join(quarantined.select(KEYS[name]).unique(), on=KEYS[name], how="anti")
        clean[name] = df
    return clean, pl.DataFrame(report)
