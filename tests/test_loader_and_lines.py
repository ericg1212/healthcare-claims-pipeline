# Copyright (c) 2026 Eric Grynspan. All rights reserved.
import sys

import pytest

from scripts import load_to_snowflake as loader
from synthea_parser.bundle_processor import ParsedBundle
from synthea_parser.parsers.eob import parse_eob

BLUE_BUTTON = "https://bluebutton.cms.gov/resources/variables/"


def _adjudication(variable, value):
    return {"category": {"coding": [{"code": BLUE_BUTTON + variable}]}, "amount": {"value": value}}


def test_claim_line_amounts_come_from_the_source():
    eob = {"id": "c1", "item": [
        {"sequence": 1, "adjudication": [
            _adjudication("line_sbmtd_chrg_amt", 63.64),
            _adjudication("line_prvdr_pmt_amt", 50.912),
        ]},
        {"sequence": 2},
    ]}
    priced, no_price = parse_eob(eob)[1]
    assert (priced.submitted_amount, priced.payment_amount) == (63.64, 50.91)
    assert (no_price.submitted_amount, no_price.payment_amount) == (None, None)


@pytest.mark.parametrize("adjudication,denied", [
    ([_adjudication("line_sbmtd_chrg_amt", 63.64)], True),
    ([_adjudication("line_sbmtd_chrg_amt", 0.0)], False),
    ([], False),
])
def test_zero_payment_is_a_denial_only_when_priced(adjudication, denied):
    eob = {
        "id": "c1",
        "insurer": {"display": "Medicaid"},
        "total": [{"category": {"coding": [{"code": "submitted"}]}, "amount": {"value": 63.64}}],
        "item": [{"sequence": 1, "adjudication": adjudication}],
    }
    assert parse_eob(eob)[0].denial_flag is denied


class FakeConnection:
    def __init__(self):
        self.calls = []

    def autocommit(self, mode):
        self.calls.append(f"autocommit={mode}")

    def cursor(self):
        return self

    def execute(self, sql):
        return self

    def fetchone(self):
        return [0]

    def commit(self):
        self.calls.append("commit")

    def rollback(self):
        self.calls.append("rollback")

    def close(self):
        pass


def _fake_load(monkeypatch, tmp_path, process_bundle):
    (tmp_path / "bundle.json").write_text("{}")
    conn = FakeConnection()
    monkeypatch.setattr(loader, "get_connection", lambda: conn)
    monkeypatch.setattr(loader, "process_bundle", process_bundle)
    monkeypatch.setattr(sys, "argv", ["load", "--fhir-dir", str(tmp_path)])
    return conn


def test_reload_commits_once(monkeypatch, tmp_path):
    conn = _fake_load(monkeypatch, tmp_path, lambda path: ParsedBundle(parsed=200, skipped=2))  # at the 1% limit
    loader.main()
    assert conn.calls == ["autocommit=False", "commit"]


def test_failed_reload_rolls_back(monkeypatch, tmp_path):
    """A crash, an unreadable file, an empty file or too many bad resources all keep the previous load."""
    def boom(path):
        raise ValueError("bad bundle")

    deliveries = [
        (boom, ValueError),
        (lambda path: None, loader.BadDeliveryError),
        (lambda path: ParsedBundle(), loader.BadDeliveryError),
        (lambda path: ParsedBundle(parsed=200, skipped=3), loader.BadDeliveryError),
    ]
    for process_bundle, error in deliveries:
        conn = _fake_load(monkeypatch, tmp_path, process_bundle)
        with pytest.raises(error):
            loader.main()
        assert conn.calls == ["autocommit=False", "rollback"]
