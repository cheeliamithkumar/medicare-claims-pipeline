# Downloads CMS DE-SynPUF sample 1 into data/raw (~100-150 MB).
# If the links stop working, grab the "Sample 1" files from
# https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files
# and unzip them into data/raw/
import sys
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
BASE = "https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/SynPUFs/Downloads/"
URLS = [
    BASE + "DE1_0_2008_Beneficiary_Summary_File_Sample_1.zip",
    BASE + "DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.zip",
    BASE + "DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.zip",
    "https://downloads.cms.gov/files/DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.zip",
]


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        target = RAW / url.rsplit("/", 1)[1]
        if not target.exists():
            print(f"Downloading {target.name} ...")
            try:
                urllib.request.urlretrieve(url, target)
            except Exception as exc:  # noqa: BLE001
                sys.exit(f"Failed: {exc}\nDownload it manually (see this file's docstring).")
        with zipfile.ZipFile(target) as zf:
            zf.extractall(RAW)
        print(f"  extracted {target.name}")
    print(f"Done. CSV files are in {RAW}")


if __name__ == "__main__":
    main()
