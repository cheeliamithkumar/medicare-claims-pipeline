-- Analysis queries. Each query starts with "-- name: <query_name>".
-- run_pipeline.py runs every query and saves the result to outputs/<query_name>.csv.

-- name: monthly_spend_trend
-- Monthly Medicare spend by claim type, with month-over-month change (LAG)
-- and a cumulative running total (SUM ... OVER).
WITH monthly AS (
    SELECT claim_month,
           claim_type,
           COUNT(*)                     AS claims,
           ROUND(SUM(payment_amount), 2) AS total_paid
    FROM fact_claims
    GROUP BY claim_month, claim_type
)
SELECT claim_month,
       claim_type,
       claims,
       total_paid,
       ROUND(100.0 * (total_paid - LAG(total_paid) OVER w)
             / NULLIF(LAG(total_paid) OVER w, 0), 1)                      AS mom_change_pct,
       ROUND(SUM(total_paid) OVER (PARTITION BY claim_type ORDER BY claim_month), 2) AS running_total
FROM monthly
WINDOW w AS (PARTITION BY claim_type ORDER BY claim_month)
ORDER BY claim_type, claim_month;

-- name: top_cost_patients
-- Top 10 patients by total spend (claims + drugs), ranked with RANK().
WITH claim_cost AS (
    SELECT patient_id, SUM(payment_amount) AS claims_paid
    FROM fact_claims GROUP BY patient_id
),
rx_cost AS (
    SELECT patient_id, SUM(total_cost) AS rx_paid
    FROM fact_rx GROUP BY patient_id
),
patient_cost AS (
    SELECT b.patient_id, b.age, b.sex, b.chronic_condition_count,
           COALESCE(c.claims_paid, 0) AS claims_paid,
           COALESCE(r.rx_paid, 0)     AS rx_paid,
           COALESCE(c.claims_paid, 0) + COALESCE(r.rx_paid, 0) AS total_paid
    FROM dim_beneficiary b
    LEFT JOIN claim_cost c ON c.patient_id = b.patient_id
    LEFT JOIN rx_cost r    ON r.patient_id = b.patient_id
)
SELECT RANK() OVER (ORDER BY total_paid DESC) AS cost_rank,
       patient_id, age, sex, chronic_condition_count,
       ROUND(claims_paid, 2) AS claims_paid,
       ROUND(rx_paid, 2)     AS rx_paid,
       ROUND(total_paid, 2)  AS total_paid,
       ROUND(100.0 * total_paid / SUM(total_paid) OVER (), 2) AS pct_of_all_spend
FROM patient_cost
ORDER BY cost_rank
LIMIT 10;

-- name: spend_by_chronic_conditions
-- Average spend per patient by number of chronic conditions.
WITH patient_cost AS (
    SELECT b.patient_id, b.chronic_condition_count,
           COALESCE(SUM(c.payment_amount), 0) AS claims_paid
    FROM dim_beneficiary b
    LEFT JOIN fact_claims c ON c.patient_id = b.patient_id
    GROUP BY b.patient_id, b.chronic_condition_count
)
SELECT chronic_condition_count,
       COUNT(*)                     AS patients,
       ROUND(AVG(claims_paid), 2)   AS avg_claims_paid_per_patient,
       ROUND(100.0 * SUM(claims_paid) / SUM(SUM(claims_paid)) OVER (), 1) AS pct_of_total_spend
FROM patient_cost
GROUP BY chronic_condition_count
ORDER BY chronic_condition_count;

-- name: readmissions_30_day
-- 30-day inpatient readmission rate: an admission within 30 days of the
-- same patient's previous discharge (LAG over each patient's stays).
WITH stays AS (
    SELECT patient_id,
           claim_id,
           COALESCE(admission_date, claim_from_date) AS admit_dt,
           COALESCE(discharge_date, claim_thru_date) AS discharge_dt
    FROM fact_claims
    WHERE claim_type = 'inpatient'
),
ordered AS (
    SELECT *,
           LAG(discharge_dt) OVER (PARTITION BY patient_id ORDER BY admit_dt) AS prev_discharge
    FROM stays
)
SELECT COUNT(*)                                                      AS inpatient_stays,
       SUM(CASE WHEN prev_discharge IS NOT NULL
                 AND julianday(admit_dt) - julianday(prev_discharge) BETWEEN 0 AND 30
                THEN 1 ELSE 0 END)                                   AS readmissions_30d,
       ROUND(100.0 * SUM(CASE WHEN prev_discharge IS NOT NULL
                 AND julianday(admit_dt) - julianday(prev_discharge) BETWEEN 0 AND 30
                THEN 1 ELSE 0 END) / COUNT(*), 2)                    AS readmission_rate_pct
FROM ordered;

-- name: top_drugs_by_cost
-- Top 10 drug codes (NDC) by total cost and their share of all drug spend.
SELECT drug_code,
       COUNT(*)                       AS fills,
       COUNT(DISTINCT patient_id)     AS patients,
       ROUND(SUM(total_cost), 2)      AS total_cost,
       ROUND(AVG(total_cost), 2)      AS avg_cost_per_fill,
       ROUND(100.0 * SUM(total_cost) / SUM(SUM(total_cost)) OVER (), 2) AS pct_of_drug_spend
FROM fact_rx
GROUP BY drug_code
ORDER BY total_cost DESC
LIMIT 10;

-- name: spend_per_patient_by_state
-- Claims spend per patient by state, split into quartiles with NTILE(4).
WITH state_cost AS (
    SELECT b.state_code,
           COUNT(DISTINCT b.patient_id)        AS patients,
           COALESCE(SUM(c.payment_amount), 0)  AS claims_paid
    FROM dim_beneficiary b
    LEFT JOIN fact_claims c ON c.patient_id = b.patient_id
    GROUP BY b.state_code
)
SELECT state_code,
       patients,
       ROUND(claims_paid / patients, 2) AS spend_per_patient,
       NTILE(4) OVER (ORDER BY claims_paid / patients DESC) AS spend_quartile
FROM state_cost
ORDER BY spend_per_patient DESC;
