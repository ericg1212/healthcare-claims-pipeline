# Copyright (c) 2026 Eric Grynspan. All rights reserved.
"""
Build the cms_plan_denials seed from CMS's Transparency in Coverage public use file.

The download is pinned by SHA-256, so a silent republish by CMS stops the extract
instead of moving a published number. Values stay as CMS wrote them, including the
'**' and 'N/A' markers; dbt staging does the typing.

    python scripts/extract_cms_denials.py
"""
import argparse
import csv
import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

import openpyxl

URL = "https://download.cms.gov/marketplace-puf/2027/transparency-in-coverage-puf.zip"
SHA256 = "72f64531e10f69e0c702a8812b78c8f603636f92128e9697672ad6bf0be84006"
WORKBOOK = "transparency-in-coverage-puf.xlsx"
SHEET = "Transparency 2027 - Ind QHP"
HEADER_ROW = 2
SEED = Path(__file__).parent.parent / "dbt_project" / "seeds" / "cms_plan_denials.csv"

DENIED = "Plan_Number_Claims_Denied_"
COLUMNS = {
    "Plan_ID": "plan_id",
    "Issuer_ID": "issuer_id",
    "Issuer_Name": "issuer_name",
    "State": "state",
    "Plan_Type": "plan_type",
    "Metal_Level": "metal_level",
    "Issuer_Claims_Received_In_Network": "issuer_claims_received",
    "Issuer_Claims_Denied_In_Network": "issuer_claims_denied",
    "Issuer_Internal_Appeals_Claims_Filed": "issuer_appeals_filed",
    "Issuer_Number_Internal_Appeals_Claims_Overturned": "issuer_appeals_overturned",
    f"{DENIED}Due_To_Administrative_Reason_In_Network": "administrative",
    f"{DENIED}Services_Excluded_In_Network": "service_excluded",
    f"{DENIED}Referral_Required_In_Network": "referral_required",
    f"{DENIED}Due_To_Member_Not_Covered_In_Network": "member_not_covered",
    f"{DENIED}Not_Medically_Necessary_Excluding_Behavioral_Health_In_Network": "medical_necessity",
    f"{DENIED}Not_Medically_Necessary_Behavioral_Health_Only_In_Network": "medical_necessity_behavioral",
    f"{DENIED}Due_To_Enrollee_Benefit_Limit_Reached_In_Network": "benefit_limit_reached",
    f"{DENIED}Due_To_Investigational_Experimental_Cosmetic_Procedure_In_Network": "investigational",
    f"{DENIED}Other_In_Network": "other",
}


def check_sha256(data: bytes, expected: str = SHA256) -> None:
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"CMS file changed: expected {expected}, got {actual}. Review before updating.")


def extract(rows) -> list[dict]:
    """Select and rename columns by header name, so a reordered sheet cannot shift values."""
    rows = list(rows)
    header = [str(cell).strip() if cell else "" for cell in rows[HEADER_ROW]]
    missing = set(COLUMNS) - set(header)
    if missing:
        raise ValueError(f"Columns missing from the CMS file: {sorted(missing)}")
    index = {name: header.index(name) for name in COLUMNS}
    plans = [
        {alias: str(row[index[name]]).strip() for name, alias in COLUMNS.items()}
        for row in rows[HEADER_ROW + 1:] if row[index["Plan_ID"]]
    ]
    return sorted(plans, key=lambda plan: plan["plan_id"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="use a local copy instead of downloading")
    args = parser.parse_args()
    data = args.zip.read_bytes() if args.zip else urllib.request.urlopen(URL, timeout=60).read()
    check_sha256(data)
    workbook = openpyxl.load_workbook(
        io.BytesIO(zipfile.ZipFile(io.BytesIO(data)).read(WORKBOOK)), read_only=True, data_only=True)
    plans = extract(workbook[SHEET].iter_rows(values_only=True))
    with SEED.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(COLUMNS.values()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(plans)
    print(f"{len(plans)} plans written to {SEED}")


if __name__ == "__main__":
    main()
