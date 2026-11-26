# tests for the data quality checks
from datetime import date

import polars as pl

from pipeline import validate


def _tables(claims_rows):
    bene = pl.DataFrame({"patient_id": ["A", "B"], "birth_date": [date(1940, 1, 1)] * 2, "age": [68, 68]})
    claims = pl.DataFrame(claims_rows, schema={
        "claim_id": pl.Utf8, "patient_id": pl.Utf8, "claim_type": pl.Utf8,
        "claim_from_date": pl.Date, "claim_thru_date": pl.Date,
        "payment_amount": pl.Float64, "claim_days": pl.Int64}, orient="row"
    ).with_columns(pl.lit(0).alias("duplicate_rows"))
    rx = pl.DataFrame({"rx_id": ["R1"], "patient_id": ["A"], "days_supply": [30],
                       "total_cost": [10.0], "patient_paid": [2.0]})
    return {"dim_beneficiary": bene, "fact_claims": claims, "fact_rx": rx}


def test_clean_data_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "QUARANTINE_DIR", tmp_path)
    t = _tables([["C1", "A", "inpatient", date(2009, 1, 1), date(2009, 1, 3), 100.0, 3]])
    clean, report = validate.run_checks(t)
    assert clean["fact_claims"].height == 1
    assert set(report["status"]) == {"PASS"}


def test_bad_claims_are_quarantined(tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "QUARANTINE_DIR", tmp_path)
    t = _tables([
        ["C1", "A", "inpatient", date(2009, 1, 1), date(2009, 1, 3), 100.0, 3],   # good
        ["C2", "A", "outpatient", date(2009, 1, 1), date(2009, 1, 1), -5.0, 1],   # negative payment
        ["C3", "B", "outpatient", date(2009, 2, 1), date(2009, 1, 1), 50.0, -30], # reversed dates
        ["C4", "Z", "outpatient", date(2009, 3, 1), date(2009, 3, 1), 20.0, 1],   # unknown patient
        ["C5", "B", "outpatient", date(2009, 4, 1), date(2009, 4, 1), 20.0, 1],   # duplicate id ...
        ["C5", "B", "outpatient", date(2009, 4, 1), date(2009, 4, 1), 20.0, 1],   # ... twice
    ])
    clean, report = validate.run_checks(t)
    assert clean["fact_claims"]["claim_id"].to_list() == ["C1"]
    claims = report.filter(report["table"] == "fact_claims")
    failed = dict(zip(claims["check"], claims["rows_failed"]))
    assert failed["negative payment"] == 1
    assert failed["end date before start date"] == 1
    assert failed["patient not in beneficiary file"] == 1
    assert failed["duplicate claim_id"] == 2
    assert (tmp_path / "fact_claims_quarantine.csv").exists()
