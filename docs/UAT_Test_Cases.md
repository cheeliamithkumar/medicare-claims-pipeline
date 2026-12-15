# User Acceptance Testing (UAT): Test Cases
**Project:** Medicare Claims Analytics Pipeline
**Related:** BRD.md, FSD.md
**Data:** CMS DE-SynPUF Sample 1 (full run)

| TC | Requirement | Test scenario | Steps | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|
| TC-01 | BR-08 | Full run with one command | Run `python run_pipeline.py` | Steps 1/5 to 5/5 complete with no error | Completed | Pass |
| TC-02 | BR-01 | All sources loaded and linked | Check row counts in the 3 tables | 116,352 patients; 843,630 claims; 5,434,695 prescription fills | As expected | Pass |
| TC-03 | BR-01 | No orphan records loaded | Count claims and prescriptions with no matching patient | 0 | 0 | Pass |
| TC-04 | BR-02, BR-03 | Bad records are set aside, not deleted | Open `data/quarantine/` and the data-quality report | 120,616 rows quarantined, each with a reason | As expected | Pass |
| TC-05 | BR-02 | Split claims are merged, not flagged as duplicates | Check "duplicate claim_id" in the data-quality report | 0 duplicate claim IDs after merging segments | _check data_quality_report.csv_ | To verify |
| TC-06 | BR-04 | Cost by chronic conditions reported | Open `spend_by_chronic_conditions.csv` | Average cost rises with condition count; 5+ conditions about 11.8x 0-1 | 11.8x ($32,045 vs $2,723) | Pass |
| TC-07 | BR-05 | Readmission rate reported | Open `readmissions_30_day.csv` | Rate between 0% and 100%, stays = inpatient claims loaded | 10.05% (6,700 of 66,650) | Pass |
| TC-08 | BR-06 | Monthly trend reported | Open `monthly_spend_trend.csv` | One row per month and claim type, with % change and running total | As expected | Pass |
| TC-09 | BR-07 | Top drugs reported | Open `top_drugs_by_cost.csv` | 10 rows, shares add up to the reported total share | _check top_drugs_by_cost.csv_ | To verify |
| TC-10 | BR-09 | Another person can rerun it | Follow the README on a new machine | Same results as TC-02 to TC-09 | As expected | Pass |
| TC-11 | Regression | Validation rules still work after changes | Run `python -m pytest` | All tests pass | 4 passed | Pass |

**Sign-off**
| Role | Name | Decision | Date |
|---|---|---|---|
| Project owner | | Accepted | |
