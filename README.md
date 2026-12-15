# Medicare Claims Analysis

I wanted a project that works with real-looking healthcare data instead of the usual Titanic / Iris datasets, so I picked the CMS synthetic Medicare claims files. They have the same structure as actual Medicare claims (patients, hospital stays, outpatient visits, prescriptions), but no real patient data.

The project has two parts:

1. A small ETL pipeline in Python (Polars) that reads the raw CSVs, cleans them, runs data quality checks and loads everything into a SQLite database.
2. SQL analysis on top of that database to answer a few questions I was curious about: what drives cost, who the most expensive patients are, how many patients come back to hospital within 30 days, and which drugs cost the most.

## Data

CMS 2008-2010 DE-SynPUF, Sample 1:
https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files

I used four files from it:

- **Beneficiary summary (2008)** - one row per patient: birth date, sex, race, state and 11 chronic condition flags
- **Inpatient claims** - hospital stays with admission/discharge dates, payment and diagnosis
- **Outpatient claims** - outpatient visits
- **Prescription drug events** - prescription fills with drug code (NDC), days supply and cost

## How it works

```
raw CSVs -> extract -> transform -> validate -> load (SQLite) -> SQL analysis -> outputs/
```

- `extract.py` - reads only the columns I need (the raw files have 80+ columns)
- `transform.py` - parses the YYYYMMDD dates, decodes sex/race codes, works out age, number of chronic conditions and length of stay, and combines inpatient + outpatient claims into one table
- `validate.py` - data quality checks (more on this below)
- `load.py` - creates the tables and indexes in SQLite
- `report.py` - runs the SQL queries, saves the results as CSV, draws the charts and writes a short summary

I organised the database as a simple star schema: `dim_beneficiary` (patients), `fact_claims` (inpatient + outpatient) and `fact_rx` (prescriptions).

### Data quality checks

Claims data is messy, so I added checks before anything gets loaded:

- duplicate claim / prescription IDs
- negative payments or drug costs
- claim end date before the start date, or a missing start date
- claims or prescriptions for patients who aren't in the beneficiary file
- zero or negative days supply
- ages outside 0-110 and hospital stays longer than a year (these are only flagged as warnings)

Rows that fail a critical check go into `data/quarantine/` with the reason attached instead of being loaded. Every check and how many rows failed is written to `outputs/data_quality_report.csv`.

One thing I learned from this: on my first run the duplicate check flagged ~22,000 outpatient claim IDs. When I looked into it, they weren't real duplicates. CMS splits long claims into two rows with the same claim ID (`SEGMENT` 1 and 2), and the segment 2 row has no dates but has its own payment amount. Dropping them would have under-counted spend, so the pipeline now merges the segments into one claim (dates from segment 1, payments added together) and only flags rows that are actually repeated.

### SQL analysis

All the queries are in `sql/analysis.sql`. I used this project to practise CTEs and window functions:

- **Monthly spend trend** - month-over-month change with `LAG` and a running total
- **Top 10 most expensive patients** - `RANK()`, plus their share of total spend
- **Spend by number of chronic conditions** - average cost per patient as conditions go up
- **30-day readmission rate** - uses `LAG` over each patient's hospital stays to find admissions within 30 days of the previous discharge
- **Top drugs by cost** - and what % of total drug spend they make up
- **Spend per patient by state** - split into quartiles with `NTILE(4)`

## Running it

```bash
pip install -r requirements.txt
python scripts/download_data.py    # downloads the CMS files into data/raw/
python run_pipeline.py
```

Tests for the data quality checks:

```bash
pytest
```

If you just want to check that the code runs without downloading ~150 MB, `python scripts/make_sample_data.py` creates a small random dataset with the same columns (with a few bad rows mixed in so the checks have something to catch). The numbers from that are random though, so the results below come from the real CMS files.

## Results

Numbers from a full run on CMS Sample 1:

- **Data loaded:** 116,352 patients, 843,630 claims (inpatient + outpatient) and 5.43M prescription fills
- **Data quality:** 15 checks, 120,616 rows quarantined - mostly prescriptions with zero days supply and claims with negative payments
- **Chronic conditions drive cost:** patients with 5 or more chronic conditions cost **11.8x more** in claims than patients with 0-1 conditions ($32,045 vs $2,723 per patient on average), and the average goes up with every extra condition
- **30-day readmission rate:** **10.05%** - 6,700 of 66,650 hospital stays were followed by another admission within 30 days
- **Spend is spread out:** the top 10 patients make up only 0.2% of total spend, and the top 10 drugs only 0.2% of drug spend

![Average spend by number of chronic conditions](images/spend_by_chronic_conditions.png)

![Monthly spend](images/monthly_spend_trend.png)

A note on the monthly chart: it looks like spending rises in 2008 and then falls through 2010, but that's mostly how the data is built, not a real trend. The patient list comes from the 2008 file, so the first few months only include claims that started at the end of 2007, and over 2009-2010 some of those patients die or leave Medicare, so fewer claims come in.

![Top 10 drugs by cost](images/top_drugs_by_cost.png)

## Project documents

I also wrote the business analysis documents for this project, to practise how a data solution is specified and signed off:

- [Business Requirements Document](docs/BRD.md) - objectives, scope, stakeholders and requirements
- [Functional Specification](docs/FSD.md) - functions, data model, business rules and calculations
- [UAT test cases](docs/UAT_Test_Cases.md) - test scenarios mapped to each requirement, with results

## What I'd do next

- Move it to PostgreSQL and schedule the pipeline
- Build a Power BI dashboard on top of the database
- Look at which diagnoses are behind the most readmissions
