# Business Requirements Document (BRD)
**Project:** Medicare Claims Analytics Pipeline
**Version:** 1.0

## 1. Background
A health insurer (payer) wants a reliable, repeatable view of what drives Medicare spending and how often patients are readmitted to hospital. Today the raw data arrives as four separate CSV files (patients, inpatient claims, outpatient claims, prescriptions) with known quality problems, and any analysis has to be rebuilt by hand each time.

## 2. Business objectives
| # | Objective | How we will know it is met |
|---|---|---|
| BO1 | Understand which patient groups drive cost | Average claims cost per patient by number of chronic conditions is reported |
| BO2 | Track hospital readmissions | 30-day readmission rate is calculated from inpatient stays |
| BO3 | Monitor spend over time | Monthly spend by claim type, with month-over-month change, is reported |
| BO4 | Trust the numbers | Every run reports data-quality results, and bad records are kept aside with a reason |
| BO5 | Save analyst time | The whole process runs with one command instead of manual steps |

## 3. Scope
**In scope**
- CMS DE-SynPUF Sample 1: 2008 beneficiary file and 2008-2010 inpatient, outpatient and prescription files
- Cleaning, validation, loading into a database and a fixed set of reports

**Out of scope**
- Real patient data (synthetic data is used to respect privacy rules such as HIPAA)
- Dashboards in a BI tool, scheduling, user access management

## 4. Stakeholders
| Role | Interest |
|---|---|
| Healthcare cost analyst (primary user) | Cost drivers, monthly trends |
| Care management team | Readmission rate, high-cost patients |
| Data quality owner | Data-quality report, quarantined records |
| Project owner / developer | Builds and maintains the pipeline |

## 5. Business requirements
| ID | Requirement | Priority |
|---|---|---|
| BR-01 | Combine the four source files into one connected data model linked by patient ID | Must |
| BR-02 | Check data for duplicates, missing or invalid dates, negative amounts and records with no matching patient before loading | Must |
| BR-03 | Keep failed records aside with the reason, never delete them silently | Must |
| BR-04 | Report average claims cost per patient by number of chronic conditions | Must |
| BR-05 | Report the 30-day inpatient readmission rate | Must |
| BR-06 | Report monthly spend by claim type with month-over-month change and running total | Should |
| BR-07 | Report top 10 drugs by cost and their share of drug spend | Should |
| BR-08 | Run the full process with a single command | Must |
| BR-09 | Document the data, rules and results so another analyst can rerun and understand them | Must |

## 6. Assumptions and constraints
- Claims split across two rows (segment 1 and 2) belong to one claim and must be combined, not treated as duplicates.
- The beneficiary list is from 2008, so later years lose patients (cohort effect); trends must be read with this in mind.
- The solution must run on a laptop with free tools (Python, SQLite).

## 7. Success criteria
- All BR-01 to BR-09 are met and pass the UAT test cases in `UAT_Test_Cases.md`.
- Data-quality results are produced on every run.
