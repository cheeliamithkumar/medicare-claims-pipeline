# Runs the queries in sql/analysis.sql, saves csvs + charts and writes a summary
import re
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import DB_PATH, OUTPUT_DIR, SQL_FILE


def load_queries() -> dict[str, str]:
    text = SQL_FILE.read_text()
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run_queries() -> dict[str, pd.DataFrame]:
    OUTPUT_DIR.mkdir(exist_ok=True)
    results = {}
    with sqlite3.connect(DB_PATH) as con:
        for name, sql in load_queries().items():
            df = pd.read_sql_query(sql, con)
            df.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
            results[name] = df
    return results


def make_charts(r: dict[str, pd.DataFrame]) -> None:
    trend = r["monthly_spend_trend"].pivot(index="claim_month", columns="claim_type", values="total_paid")
    ax = trend.plot(figsize=(10, 4.5), title="Monthly Medicare claims spend")
    ax.set_xlabel("Month"); ax.set_ylabel("Total paid (USD)")
    plt.tight_layout(); plt.savefig(OUTPUT_DIR / "monthly_spend_trend.png", dpi=150); plt.close()

    cc = r["spend_by_chronic_conditions"]
    ax = cc.plot.bar(x="chronic_condition_count", y="avg_claims_paid_per_patient", legend=False, rot=0,
                     figsize=(8, 4.5), title="Average claims spend per patient by number of chronic conditions")
    ax.set_xlabel("Number of chronic conditions"); ax.set_ylabel("Avg paid per patient (USD)")
    plt.tight_layout(); plt.savefig(OUTPUT_DIR / "spend_by_chronic_conditions.png", dpi=150); plt.close()

    drugs = r["top_drugs_by_cost"].sort_values("total_cost")
    ax = drugs.plot.barh(x="drug_code", y="total_cost", legend=False, figsize=(8, 4.5),
                         title="Top 10 drugs by total cost")
    ax.set_xlabel("Total cost (USD)"); ax.set_ylabel("Drug code (NDC)")
    plt.tight_layout(); plt.savefig(OUTPUT_DIR / "top_drugs_by_cost.png", dpi=150); plt.close()


def write_summary(r: dict[str, pd.DataFrame], dq: pd.DataFrame, counts: dict[str, int]) -> str:
    cc = r["spend_by_chronic_conditions"]
    low = cc[cc.chronic_condition_count <= 1].avg_claims_paid_per_patient.mean()
    high = cc[cc.chronic_condition_count >= 5].avg_claims_paid_per_patient.mean()
    top10 = r["top_cost_patients"].pct_of_all_spend.sum()
    readm = r["readmissions_30_day"].iloc[0]
    drugs = r["top_drugs_by_cost"].pct_of_drug_spend.sum()
    quarantined = int(dq.loc[dq.status == "QUARANTINED", "rows_failed"].sum())
    lines = [
        "# Key findings",
        "",
        f"- Rows loaded: {counts['dim_beneficiary']:,} patients, {counts['fact_claims']:,} claims, "
        f"{counts['fact_rx']:,} prescription fills.",
        f"- Data quality: {len(dq)} checks run; {quarantined:,} rows quarantined "
        f"({(dq.status == 'PASS').sum()} checks passed).",
        f"- Patients with 5+ chronic conditions cost on average {high / low:.1f}x more in claims "
        f"than patients with 0-1 conditions (${high:,.0f} vs ${low:,.0f}).",
        f"- The top 10 patients account for {top10:.1f}% of all spend.",
        f"- 30-day inpatient readmission rate: {readm.readmission_rate_pct}% "
        f"({int(readm.readmissions_30d):,} of {int(readm.inpatient_stays):,} stays).",
        f"- The top 10 drugs account for {drugs:.1f}% of total drug spend.",
    ]
    text = "\n".join(lines) + "\n"
    (OUTPUT_DIR / "summary.md").write_text(text)
    return text
