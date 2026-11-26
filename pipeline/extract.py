# Reads the raw CMS csv files.
# Only pulls the columns I actually use - the full files have 80+ columns.
import polars as pl

from .config import CHRONIC_CONDITIONS, FILES, RAW_DIR

BENE_COLS = [
    "DESYNPUF_ID", "BENE_BIRTH_DT", "BENE_DEATH_DT", "BENE_SEX_IDENT_CD",
    "BENE_RACE_CD", "SP_STATE_CODE", *CHRONIC_CONDITIONS.keys(),
]
INPATIENT_COLS = [
    "DESYNPUF_ID", "CLM_ID", "SEGMENT", "CLM_FROM_DT", "CLM_THRU_DT", "PRVDR_NUM",
    "CLM_PMT_AMT", "CLM_ADMSN_DT", "NCH_BENE_DSCHRG_DT", "CLM_UTLZTN_DAY_CNT",
    "ICD9_DGNS_CD_1",
]
OUTPATIENT_COLS = [
    "DESYNPUF_ID", "CLM_ID", "SEGMENT", "CLM_FROM_DT", "CLM_THRU_DT", "PRVDR_NUM",
    "CLM_PMT_AMT", "ICD9_DGNS_CD_1",
]
RX_COLS = [
    "DESYNPUF_ID", "PDE_ID", "SRVC_DT", "PROD_SRVC_ID", "QTY_DSPNSD_NUM",
    "DAYS_SUPLY_NUM", "PTNT_PAY_AMT", "TOT_RX_CST_AMT",
]

# keep ids and codes as text so leading zeros don't get dropped
TEXT = {c: pl.Utf8 for c in [
    "DESYNPUF_ID", "CLM_ID", "PDE_ID", "PRVDR_NUM", "PROD_SRVC_ID",
    "ICD9_DGNS_CD_1", "SP_STATE_CODE", "BENE_BIRTH_DT", "BENE_DEATH_DT",
    "CLM_FROM_DT", "CLM_THRU_DT", "CLM_ADMSN_DT", "NCH_BENE_DSCHRG_DT", "SRVC_DT",
]}


def _read(name: str, columns: list[str]) -> pl.DataFrame:
    path = RAW_DIR / FILES[name]
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run scripts/download_data.py (real CMS data) "
            "or scripts/make_sample_data.py (small test sample) first."
        )
    overrides = {c: t for c, t in TEXT.items() if c in columns}
    return pl.read_csv(path, columns=columns, schema_overrides=overrides,
                       infer_schema_length=10000)


def extract_all() -> dict[str, pl.DataFrame]:
    return {
        "beneficiary": _read("beneficiary", BENE_COLS),
        "inpatient": _read("inpatient", INPATIENT_COLS),
        "outpatient": _read("outpatient", OUTPATIENT_COLS),
        "rx": _read("rx", RX_COLS),
    }
