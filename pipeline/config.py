# paths and file names
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
QUARANTINE_DIR = ROOT / "data" / "quarantine"
DB_PATH = ROOT / "data" / "medicare.db"
SQL_FILE = ROOT / "sql" / "analysis.sql"
OUTPUT_DIR = ROOT / "outputs"

# CMS DE-SynPUF sample 1 file names
FILES = {
    "beneficiary": "DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv",
    "inpatient": "DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv",
    "outpatient": "DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv",
    "rx": "DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv",
}

# chronic condition columns (1 = yes, 2 = no)
CHRONIC_CONDITIONS = {
    "SP_ALZHDMTA": "alzheimers",
    "SP_CHF": "heart_failure",
    "SP_CHRNKIDN": "kidney_disease",
    "SP_CNCR": "cancer",
    "SP_COPD": "copd",
    "SP_DEPRESSN": "depression",
    "SP_DIABETES": "diabetes",
    "SP_ISCHMCHT": "ischemic_heart",
    "SP_OSTEOPRS": "osteoporosis",
    "SP_RA_OA": "arthritis",
    "SP_STRKETIA": "stroke",
}
