# extract -> transform -> validate -> load -> analysis
import time

import pandas as pd
import polars as pl

from pipeline.config import DB_PATH, OUTPUT_DIR
from pipeline.extract import extract_all
from pipeline.load import load_all
from pipeline.report import make_charts, run_queries, write_summary
from pipeline.transform import transform_all
from pipeline.validate import run_checks


def main() -> None:
    start = time.perf_counter()
    print("1/5 Extracting raw CMS files ...")
    raw = extract_all()
    print("    " + ", ".join(f"{k}: {v.height:,} rows" for k, v in raw.items()))

    print("2/5 Transforming into star schema ...")
    tables = transform_all(raw)

    print("3/5 Running data-quality checks ...")
    clean, dq = run_checks(tables)
    OUTPUT_DIR.mkdir(exist_ok=True)
    dq.write_csv(OUTPUT_DIR / "data_quality_report.csv")
    with pl.Config(tbl_rows=-1, fmt_str_lengths=40):
        print(dq.select("table", "check", "rows_failed", "status"))

    print(f"4/5 Loading clean tables into {DB_PATH.name} ...")
    load_all(clean)

    print("5/5 Running SQL analysis and building charts ...")
    results = run_queries()
    make_charts(results)
    summary = write_summary(results, pd.DataFrame(dq.to_dicts()),
                            {k: v.height for k, v in clean.items()})
    print("\n" + summary)
    print(f"Done in {time.perf_counter() - start:.1f}s. Results are in {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
