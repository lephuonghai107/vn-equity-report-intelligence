# -*- coding: utf-8 -*-
"""Dùng lại dữ liệu báo cáo đã có thay vì tải/trích xuất lại (30/12/2026)."""
import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from report_intel import cli
from report_intel.discovery import normalize_item, process_item, run_bundle
from report_intel.sources import EnvState, ReportCandidate, _download_candidate


def _download_args(tmp_path, tickers="VCB", max_per_ticker=2, refresh=False):
    return argparse.Namespace(
        tickers=tickers,
        watchlist=str(tmp_path / "watchlist.yaml"),
        output=str(tmp_path / "data" / "reports"),
        knowledge=str(tmp_path / "knowledge"),
        all=False, all_tickers=False, sources="both", start="", end="",
        lookback_days=365, max_pages=5, delay=0, cache_stop=50,
        max_per_ticker=max_per_ticker, selenium=False, insecure_ssl=False,
        no_cache=False, refresh=refresh, strict_ticker_scan=False)


def _seed_reports(tmp_path, ticker, count):
    folder = tmp_path / "data" / "reports" / "2026" / ticker
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        (folder / f"{ticker.lower()}_{i}.pdf").write_bytes(
            f"%PDF-1.4 {ticker} {i}".encode())


def test_download_skips_network_when_store_already_enough(tmp_path):
    _seed_reports(tmp_path, "VCB", 2)
    with patch.object(cli.core, "CafeFCrawler",
                      side_effect=AssertionError("không được chạm mạng")):
        assert cli.cmd_download(_download_args(tmp_path)) == 0


def test_download_only_scans_deficit_tickers(tmp_path):
    _seed_reports(tmp_path, "VCB", 2)
    _seed_reports(tmp_path, "BCM", 1)
    seen = {}

    class FakeCrawler:
        def __init__(self, **kwargs):
            seen["allowlist"] = kwargs["ticker_allowlist"]
            self.ticker_universe = set()

        def run(self):
            pass

        def close_listing_driver(self):
            pass

    args = _download_args(tmp_path, tickers="VCB,BCM", max_per_ticker=2)
    with patch.object(cli.core, "CafeFCrawler", FakeCrawler), \
            patch.object(cli.core, "export_combined_metadata",
                         return_value=None):
        assert cli.cmd_download(args) == 0
    assert seen["allowlist"] == ["BCM"]


def test_extracted_records_count_as_existing_data(tmp_path):
    # PDF gốc không còn nhưng record đã trích xuất vẫn là dữ liệu đã có.
    reports = tmp_path / "knowledge" / "VCB" / "reports"
    reports.mkdir(parents=True)
    for i in range(2):
        (reports / f"vcb_{i}.json").write_text(json.dumps({
            "ticker": "VCB", "report_date": f"2026-12-0{i + 1}",
            "title": f"VCB {i}", "target_price_vnd": 70000 + i,
            "local_file": f"/old/vcb_{i}.pdf"}), encoding="utf-8")
    counts = cli._count_reports_per_ticker(
        tmp_path / "data" / "reports", ["VCB"], tmp_path / "knowledge")
    assert counts == {"VCB": 2}


def test_invalid_file_does_not_count_as_existing(tmp_path):
    folder = tmp_path / "data" / "reports" / "2026" / "VCB"
    folder.mkdir(parents=True)
    (folder / "fake.pdf").write_bytes(b"<html>not a pdf</html>")
    counts = cli._count_reports_per_ticker(
        tmp_path / "data" / "reports", ["VCB"], tmp_path / "knowledge")
    assert counts == {"VCB": 0}


def test_extract_reuses_record_and_text(tmp_path):
    _seed_reports(tmp_path, "VCB", 1)
    args = argparse.Namespace(
        tickers="VCB", watchlist=str(tmp_path / "watchlist.yaml"),
        output=str(tmp_path / "data" / "reports"),
        knowledge=str(tmp_path / "knowledge"), all=False, force=False)
    calls = []

    def fake_read(path):
        calls.append(path)
        return ("VCB Khuyến nghị Mua, giá mục tiêu 72.300 đồng/cp. " * 20,
                3, "fake", [])

    with patch.object(cli, "read_document_text", fake_read):
        assert cli.cmd_extract(args) == 0
        assert cli.cmd_extract(args) == 0
    assert len(calls) == 1  # lần hai dùng lại, không đọc lại PDF
    record = json.loads(
        (tmp_path / "knowledge" / "VCB" / "reports" / "vcb_0.json")
        .read_text(encoding="utf-8"))
    assert record["source_sha256"]


def test_bundle_reuses_existing_file_without_fetch(tmp_path):
    (tmp_path / "vietstock-23328.pdf").write_bytes(b"%PDF-1.4 existing")
    entry = normalize_item({"source": "vietstock", "id": 23328},
                           "ticker", "VCB")
    with patch("report_intel.discovery._fetch",
               side_effect=AssertionError("không được tải lại")):
        out = process_item(entry, tmp_path, set())
    assert out["reused"] is True
    assert out["access_level"] == "full_text"
    assert out["sha256"]


def test_bundle_reuses_via_old_manifest(tmp_path):
    (tmp_path / "2026-12-17_vcb-cap-nhat.pdf").write_bytes(b"%PDF-1.4 old")
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": [{
        "id": "999", "pdf_url": "https://example.com/vcb.pdf",
        "path": "/may-cu/2026-12-17_vcb-cap-nhat.pdf"}]}),
        encoding="utf-8")
    with patch("report_intel.discovery._fetch",
               side_effect=AssertionError("không được tải lại")):
        manifest = run_bundle(
            [{"source": "vietstock", "id": 999,
              "pdf_url": "https://example.com/vcb.pdf"}],
            "ticker", "VCB", tmp_path)
    assert manifest["summary_reused"] == 1
    assert manifest["entries"][0]["reused"] is True


def test_env_state_missing_file_is_not_reused(tmp_path):
    state = EnvState(tmp_path / "environments" / "ssi")
    cand = ReportCandidate(
        source_id="ssi", category="company", title="VCB",
        detail_url="https://example.com/detail",
        file_url="https://example.com/vcb.pdf", ticker="VCB",
        local_file=str(tmp_path / "da-xoa.pdf"), status="downloaded")
    state.upsert(cand)
    assert state.known_local_file(cand.file_url) is None
    assert state.known_downloaded(cand.file_url) is False


def test_download_candidate_reuses_valid_existing_file(tmp_path):
    folder = tmp_path / "data" / "reports" / "ssi" / "company" / "VCB"
    folder.mkdir(parents=True)
    (folder / "2026-12-17_vcb-cap-nhat.pdf").write_bytes(b"%PDF-1.4 co san")
    cand = ReportCandidate(
        source_id="ssi", category="company", title="VCB cap nhat",
        detail_url="", file_url="https://example.com/vcb.pdf",
        ticker="VCB", report_date="2026-12-17")

    class NoNetwork:
        def get(self, *a, **k):
            raise AssertionError("không được tải lại")

    _download_candidate(NoNetwork(), cand, tmp_path, lambda msg: None)
    assert cand.status == "skipped_cached"
    assert cand.sha256
