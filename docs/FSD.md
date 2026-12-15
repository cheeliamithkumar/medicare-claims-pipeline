# Functional Specification Document (FSD)
**Project:** Medicare Claims Analytics Pipeline
**Version:** 1.0
**Related:** BRD.md (business requirements BR-01 to BR-09)

## 1. Overview
The solution is a Python and SQL pipeline with five steps, run by `python run_pipeline.py`:

`raw CSV files -> extract -> transform -> validate -> load (SQLite) -> SQL analysis -> outputs/`

## 2. Functional requirements
| ID | Function | Description | Traces to |
|---|---|---|---|
| FR-01 | Extract | Read only the needed columns from the 4 CMS files; keep ID and code columns as text so leading zeros are kept | BR-01 |
| FR-02 | Transform | Convert YYYYMMDD text to dates, decode sex and race codes, calculate age, chronic-condition count, length of stay and claim month | BR-01 |
| FR-03 | Merge claim segments | Combine rows with the same claim ID (segment 1 and 2): dates from segment 1, payments added together | BR-01, BR-02 |
| FR-04 | Validate | Run 15 checks; critical failures are quarantined, warnings are only logged (see section 4) | BR-02, BR-03 |
| FR-05 | Quarantine | Write failed rows to `data/quarantine/` with a `dq_reason` column | BR-03 |
| FR-06 | Load | Create `dim_beneficiary`, `fact_claims`, `fact_rx` in `data/medicare.db` with primary keys and indexes | BR-01 |
| FR-07 | Analyse | Run 6 named SQL queries from `sql/analysis.sql` and save each result as CSV | BR-04 to BR-07 |
| FR-08 | Report | Create charts and `summary.md` with the key findings | BR-04 to BR-07, BR-09 |
| FR-09 | Single command | `run_pipeline.py` runs FR-01 to FR-08 in order and prints progress | BR-08 |

## 3. Data model (star schema)
| Table | One row per | Key columns |
|---|---|---|
| dim_beneficiary | patient | patient_id (PK), age, sex, race, state_code, 11 condition flags, chronic_condition_count |
| fact_claims | claim (inpatient or outpatient) | claim_id (PK), patient_id, claim_type, claim_from_date, claim_thru_date, payment_amount, claim_days, claim_month |
| fact_rx | prescription fill | rx_id (PK), patient_id, service_date, drug_code, days_supply, total_cost |

## 4. Business rules (validation)
| Rule | Table | Type |
|---|---|---|
| Missing patient ID | patients | Critical |
| Unparseable birth date; age outside 0-110 | patients | Warning |
| Same claim and segment repeated (true duplicate); duplicate claim ID | claims | Critical |
| Negative payment; end date before start date; missing start date | claims | Critical |
| Claim for a patient not in the beneficiary file | claims | Critical |
| Inpatient stay longer than 365 days | claims | Warning |
| Duplicate prescription ID; zero or negative days supply; negative cost | prescriptions | Critical |
| Patient paid more than total cost | prescriptions | Warning |
| Prescription for a patient not in the beneficiary file | prescriptions | Critical |

## 5. Calculations
- **Cost by chronic conditions:** average of total claims payment per patient, grouped by chronic_condition_count.
- **30-day readmission:** for each patient's inpatient stays ordered by admission date, an admission 0-30 days after the previous discharge (found with `LAG`) counts as a readmission. Rate = readmissions / all stays.
- **Monthly trend:** total payment per month and claim type, month-over-month % change with `LAG`, running total with `SUM() OVER`.

## 6. Outputs
| Output | Location |
|---|---|
| Clean database | `data/medicare.db` |
| Data-quality report | `outputs/data_quality_report.csv` |
| Quarantined records | `data/quarantine/*.csv` |
| Query results | `outputs/<query_name>.csv` |
| Charts and summary | `outputs/*.png`, `outputs/summary.md` |

## 7. Non-functional requirements
- Runs on a laptop; full CMS sample (about 6.5M rows) processes in minutes.
- Read-only use of source files; reruns give the same results.
- Unit tests (`pytest`) cover the validation rules and segment merging.
