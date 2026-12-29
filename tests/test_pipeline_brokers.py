# -*- coding: utf-8 -*-
"""Tầng crawl CTCK trong pipeline: đếm khử trùng, phần thiếu, thứ tự nguồn."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from report_intel.cli import (_broker_deficit, _count_reports_per_ticker,
                              _order_broker_sources)


def test_count_dedupes_same_report_across_sources(tmp_path):
    agg = tmp_path / "2026" / "DHC"
    broker = tmp_path / "ssi" / "company" / "DHC"
    bcm = tmp_path / "vietcap" / "company" / "BCM"
    for folder in (agg, broker, bcm):
        folder.mkdir(parents=True)
    (agg / "dhc_a.pdf").write_bytes(b"%PDF-same")
    (broker / "dhc_a_copy.pdf").write_bytes(b"%PDF-same")
    (broker / "dhc_b.pdf").write_bytes(b"%PDF-other")
    (bcm / "bcm_a.pdf").write_bytes(b"%PDF-bcm")
    (tmp_path / "2026" / "HPG").mkdir(parents=True)
    (tmp_path / "2026" / "HPG" / "hpg.pdf").write_bytes(b"%PDF-hpg")

    counts = _count_reports_per_ticker(tmp_path, ["DHC", "BCM"])
    assert counts == {"DHC": 2, "BCM": 1}


def test_deficit_only_for_short_tickers():
    assert _broker_deficit({"DHC": 20, "BCM": 1}, 20) == {"BCM": 19}
    assert _broker_deficit({"DHC": 25}, 20) == {}


def test_verified_public_brokers_first():
    sources = [
        SimpleNamespace(id="mbs", seed_status="candidate_seed", access="public"),
        SimpleNamespace(id="vietcap", seed_status="verified_seed",
                        access="login_maybe"),
        SimpleNamespace(id="ssi", seed_status="verified_seed", access="public"),
    ]
    assert [s.id for s in _order_broker_sources(sources)] == [
        "ssi", "vietcap", "mbs"]
