# Copyright (c) 2026 Eric Grynspan. All rights reserved.
import pytest

from scripts.extract_cms_denials import COLUMNS, check_sha256, extract


def _sheet(header):
    values = {name: f"value of {name}" for name in COLUMNS}
    values["Issuer_Claims_Denied_In_Network"] = "**"
    return [["title"], ["legend"], header, [values.get(name) for name in header], [None] * len(header)]


def test_extract_reads_by_column_name_and_keeps_cms_markers():
    header = ["Unrelated"] + list(reversed(COLUMNS))
    [plan] = extract(_sheet(header))
    assert plan["plan_id"] == "value of Plan_ID"
    assert plan["issuer_claims_denied"] == "**"


def test_extract_rejects_a_missing_column():
    with pytest.raises(ValueError, match="Plan_ID"):
        extract(_sheet([name for name in COLUMNS if name != "Plan_ID"]))


def test_changed_source_file_stops_the_build():
    with pytest.raises(ValueError, match="CMS file changed"):
        check_sha256(b"republished file")
