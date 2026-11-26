# Cleans the raw data and builds the 3 tables:
#   dim_beneficiary - one row per patient
#   fact_claims     - inpatient + outpatient claims together
#   fact_rx         - prescriptions
import polars as pl

from .config import CHRONIC_CONDITIONS

SEX = {"1": "Male", "2": "Female"}
RACE = {"1": "White", "2": "Black", "3": "Other", "5": "Hispanic"}
REFERENCE_YEAR = 2008  # beneficiary file is for 2008


def _to_date(col: str) -> pl.Expr:
    # dates come in as YYYYMMDD, blanks -> null
    return pl.col(col).str.strip_chars().str.strptime(pl.Date, "%Y%m%d", strict=False)


def transform_beneficiary(df: pl.DataFrame) -> pl.DataFrame:
    flags = [(pl.col(src) == 1).alias(name) for src, name in CHRONIC_CONDITIONS.items()]
    out = (
        df.with_columns(
            _to_date("BENE_BIRTH_DT").alias("birth_date"),
            _to_date("BENE_DEATH_DT").alias("death_date"),
            pl.col("BENE_SEX_IDENT_CD").cast(pl.Utf8).replace_strict(SEX, default="Unknown").alias("sex"),
            pl.col("BENE_RACE_CD").cast(pl.Utf8).replace_strict(RACE, default="Unknown").alias("race"),
            pl.col("SP_STATE_CODE").alias("state_code"),
            *flags,
        )
        .with_columns(
            (REFERENCE_YEAR - pl.col("birth_date").dt.year()).alias("age"),
            pl.sum_horizontal([pl.col(n).cast(pl.Int8) for n in CHRONIC_CONDITIONS.values()])
            .alias("chronic_condition_count"),
        )
        .select(
            pl.col("DESYNPUF_ID").alias("patient_id"),
            "birth_date", "death_date", "age", "sex", "race", "state_code",
            *CHRONIC_CONDITIONS.values(), "chronic_condition_count",
        )
    )
    # just in case a patient shows up twice
    return out.unique(subset="patient_id", keep="first")


def merge_segments(df: pl.DataFrame) -> pl.DataFrame:
    # Long claims are split into 2 rows with the same CLM_ID (SEGMENT 1 and 2).
    # Segment 2 has no dates but has its own payment, so: keep segment 1's
    # details and add up the payments -> one row per claim.
    other_cols = [c for c in df.columns if c not in ("CLM_ID", "SEGMENT", "CLM_PMT_AMT")]
    return (
        df.sort(["CLM_ID", "SEGMENT"])
        .group_by("CLM_ID", maintain_order=True)
        .agg(
            *[pl.col(c).first() for c in other_cols],
            pl.col("CLM_PMT_AMT").sum(),
            pl.col("SEGMENT").n_unique().alias("segments"),
            # same claim + same segment more than once = a real duplicate
            (pl.len() - pl.col("SEGMENT").n_unique()).alias("duplicate_rows"),
        )
    )


def _claims_frame(df: pl.DataFrame, claim_type: str) -> pl.DataFrame:
    df = merge_segments(df)
    if claim_type == "inpatient":
        stay = [_to_date("CLM_ADMSN_DT").alias("admission_date"),
                _to_date("NCH_BENE_DSCHRG_DT").alias("discharge_date")]
    else:  # outpatient has no admission/discharge dates
        stay = [pl.lit(None, pl.Date).alias("admission_date"),
                pl.lit(None, pl.Date).alias("discharge_date")]
    return df.select(
        pl.col("CLM_ID").alias("claim_id"),
        pl.col("DESYNPUF_ID").alias("patient_id"),
        pl.lit(claim_type).alias("claim_type"),
        _to_date("CLM_FROM_DT").alias("claim_from_date"),
        _to_date("CLM_THRU_DT").alias("claim_thru_date"),
        pl.col("PRVDR_NUM").alias("provider_id"),
        pl.col("CLM_PMT_AMT").cast(pl.Float64).alias("payment_amount"),
        pl.col("ICD9_DGNS_CD_1").alias("primary_diagnosis"),
        pl.col("segments"),
        pl.col("duplicate_rows"),
        *stay,
    )


def transform_claims(inpatient: pl.DataFrame, outpatient: pl.DataFrame) -> pl.DataFrame:
    claims = pl.concat([_claims_frame(inpatient, "inpatient"),
                        _claims_frame(outpatient, "outpatient")])
    return claims.with_columns(
        # length of stay in days
        ((pl.col("claim_thru_date") - pl.col("claim_from_date")).dt.total_days() + 1)
        .alias("claim_days"),
        pl.col("claim_from_date").dt.strftime("%Y-%m").alias("claim_month"),
    )


def transform_rx(df: pl.DataFrame) -> pl.DataFrame:
    return df.select(
        pl.col("PDE_ID").alias("rx_id"),
        pl.col("DESYNPUF_ID").alias("patient_id"),
        _to_date("SRVC_DT").alias("service_date"),
        pl.col("PROD_SRVC_ID").alias("drug_code"),
        pl.col("QTY_DSPNSD_NUM").cast(pl.Float64).alias("quantity"),
        pl.col("DAYS_SUPLY_NUM").cast(pl.Int64).alias("days_supply"),
        pl.col("PTNT_PAY_AMT").cast(pl.Float64).alias("patient_paid"),
        pl.col("TOT_RX_CST_AMT").cast(pl.Float64).alias("total_cost"),
    ).with_columns(pl.col("service_date").dt.strftime("%Y-%m").alias("service_month"))


def transform_all(raw: dict[str, pl.DataFrame]) -> dict[str, pl.DataFrame]:
    return {
        "dim_beneficiary": transform_beneficiary(raw["beneficiary"]),
        "fact_claims": transform_claims(raw["inpatient"], raw["outpatient"]),
        "fact_rx": transform_rx(raw["rx"]),
    }
