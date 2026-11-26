# Makes a small random dataset with the same columns as the CMS files,
# just to test the pipeline without downloading everything. Numbers are random!
# Also adds a few bad rows (duplicates, negative payment, wrong dates, unknown
# patient) to make sure the quality checks catch them.
import csv
import random
from datetime import date, timedelta
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
random.seed(42)
N_PATIENTS = 2000
CONDITIONS = ["SP_ALZHDMTA", "SP_CHF", "SP_CHRNKIDN", "SP_CNCR", "SP_COPD", "SP_DEPRESSN",
              "SP_DIABETES", "SP_ISCHMCHT", "SP_OSTEOPRS", "SP_RA_OA", "SP_STRKETIA"]
PREVALENCE = [0.2, 0.28, 0.17, 0.07, 0.13, 0.21, 0.37, 0.42, 0.18, 0.15, 0.04]
DIAGNOSES = ["4280", "486", "41401", "49121", "5990", "42731", "25000", "4019", "V5789", "78650"]
DRUGS = [f"{random.randint(10000, 99999)}0{random.randint(1000, 9999)}" for _ in range(150)]
START, END = date(2008, 1, 1), date(2010, 12, 31)


def ymd(d: date) -> str:
    return d.strftime("%Y%m%d")


def rand_date() -> date:
    return START + timedelta(days=random.randint(0, (END - START).days))


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(RAW / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows):,} rows")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    patients = [f"{random.getrandbits(64):016X}" for _ in range(N_PATIENTS)]
    burden = {}

    bene_rows = []
    for pid in patients:
        flags = [1 if random.random() < p else 2 for p in PREVALENCE]
        burden[pid] = flags.count(1)
        birth = date(random.randint(1915, 1943), random.randint(1, 12), random.randint(1, 28))
        death = ymd(date(2008, random.randint(1, 12), 15)) if random.random() < 0.02 else ""
        bene_rows.append([pid, ymd(birth), death, random.choice([1, 2]), random.choice([1, 1, 1, 2, 3, 5]),
                          random.randint(1, 54), *flags])
    write("DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv",
          ["DESYNPUF_ID", "BENE_BIRTH_DT", "BENE_DEATH_DT", "BENE_SEX_IDENT_CD", "BENE_RACE_CD",
           "SP_STATE_CODE", *CONDITIONS], bene_rows)

    ip_rows, clm = [], 100000000000
    for pid in patients:
        for _ in range(random.choices([0, 1, 2, 3], weights=[70, 18, 8, 4])[0] + (burden[pid] >= 5)):
            clm += 1
            admit = rand_date()
            stay = max(1, int(random.expovariate(1 / 5)))
            disch = admit + timedelta(days=stay)
            paid = round(random.lognormvariate(8.8, 0.7) * (1 + 0.15 * burden[pid]), -1)
            ip_rows.append([pid, clm, 1, ymd(admit), ymd(disch), f"{random.randint(10000, 99999)}",
                            paid, ymd(admit), ymd(disch), stay, random.choice(DIAGNOSES)])
            if random.random() < 0.15:  # some patients come back soon after discharge
                clm += 1
                re_admit = disch + timedelta(days=random.randint(2, 28))
                re_disch = re_admit + timedelta(days=max(1, stay // 2))
                ip_rows.append([pid, clm, 1, ymd(re_admit), ymd(re_disch), f"{random.randint(10000, 99999)}",
                                round(paid * 0.8, -1), ymd(re_admit), ymd(re_disch), max(1, stay // 2),
                                random.choice(DIAGNOSES)])
    ip_rows.append(ip_rows[0])                                   # exact duplicate row
    ip_rows.append(["FFFFFFFFFFFFFFFF", 199999999999, 1, "20090105", "20090110", "12345",
                    9000, "20090105", "20090110", 5, "486"])     # unknown patient
    write("DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv",
          ["DESYNPUF_ID", "CLM_ID", "SEGMENT", "CLM_FROM_DT", "CLM_THRU_DT", "PRVDR_NUM", "CLM_PMT_AMT",
           "CLM_ADMSN_DT", "NCH_BENE_DSCHRG_DT", "CLM_UTLZTN_DAY_CNT", "ICD9_DGNS_CD_1"], ip_rows)

    op_rows, clm = [], 500000000000
    for pid in patients:
        for _ in range(random.randint(0, 6) + burden[pid]):
            clm += 1
            d = rand_date()
            paid = round(random.lognormvariate(4.6, 1.0) * (1 + 0.1 * burden[pid]), -1)
            op_rows.append([pid, clm, 1, ymd(d), ymd(d), f"{random.randint(10000, 99999)}", paid,
                            random.choice(DIAGNOSES)])
            if random.random() < 0.015:  # some claims have a 2nd segment (no dates, extra payment)
                op_rows.append([pid, clm, 2, "", "", "", round(paid * 0.3, -1), ""])
    first_seg = [r for r in op_rows if r[2] == 1]
    first_seg[5][6] = -250.0                                     # negative payment
    first_seg[9][4] = ymd(date(2007, 12, 1))                     # end date before start date
    write("DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv",
          ["DESYNPUF_ID", "CLM_ID", "SEGMENT", "CLM_FROM_DT", "CLM_THRU_DT", "PRVDR_NUM", "CLM_PMT_AMT",
           "ICD9_DGNS_CD_1"], op_rows)

    rx_rows, pde = [], 800000000000
    drug_price = {d: random.lognormvariate(3.2, 1.1) for d in DRUGS}
    for pid in patients:
        for _ in range(random.randint(0, 8) + 3 * burden[pid]):
            pde += 1
            drug = random.choice(DRUGS)
            days = random.choice([30, 30, 30, 60, 90])
            cost = round(drug_price[drug] * days / 30, 2)
            rx_rows.append([pid, pde, ymd(rand_date()), drug, days, days,
                            round(cost * random.uniform(0, 0.3), 2), cost])
    rx_rows[3][5] = 0                                            # zero days supply
    write("DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv",
          ["DESYNPUF_ID", "PDE_ID", "SRVC_DT", "PROD_SRVC_ID", "QTY_DSPNSD_NUM", "DAYS_SUPLY_NUM",
           "PTNT_PAY_AMT", "TOT_RX_CST_AMT"], rx_rows)
    print(f"Sample data written to {RAW} (random test data, not real findings)")


if __name__ == "__main__":
    main()
