# -*- coding: utf-8 -*-
"""Kiểm thử offline: không mạng, không file thật của bên thứ ba."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from report_intel.brief import render_brief
from report_intel.cli import load_watchlist
from report_intel.extract import extract_report, parse_vn_number
from report_intel.voice import aggregate_metrics, render_voice_profile, style_metrics

SAMPLE = (
    "DHC - Khuyến nghị Mua, giá mục tiêu 36.000 đồng/cp, upside 20,0%. "
    "Thị giá hiện tại 30.000 đồng/cp. Chúng tôi cho rằng doanh thu thuần "
    "năm 2027F đạt 2.100 tỷ đồng, tăng 15% YoY nhờ bàn giao dự án mới. "
    "Lợi nhuận sau thuế 2027F ước tính 450 tỷ đồng. EPS 2027F đạt 3.850 đồng. "
    "Do đó định giá còn dư địa, tuy nhiên rủi ro là giá nguyên liệu đầu vào."
)


def test_parse_vn_number():
    assert parse_vn_number("36.000") == 36000
    assert parse_vn_number("1.234,5") == 1234.5
    assert parse_vn_number("7,8") == 7.8
    assert parse_vn_number("") is None


def test_extract_report():
    record = extract_report(SAMPLE, "DHC cập nhật")
    assert record["target_price_vnd"] == 36000
    assert record["current_price_vnd"] == 30000
    assert record["upside_computed_pct"] == 20.0
    assert record["forecast_lines"]
    assert record["driver_signals"] or record["risk_signals"]


def test_voice_and_brief():
    metrics = style_metrics(SAMPLE * 4)
    profile = render_voice_profile("DHC", aggregate_metrics([metrics]))
    assert "dấu vân tay" in profile.lower()
    record = extract_report(SAMPLE, "DHC cập nhật")
    brief = render_brief("DHC", [{**record, "report_date": "2026-12-29",
                                  "title": "Mẫu"}], {"question": "Kiểm thử"})
    assert "không phải quan điểm nhà" in brief


def test_watchlist():
    root = Path(__file__).resolve().parents[1]
    watch = load_watchlist(root / "config" / "watchlist.yaml")
    tickers = [w["ticker"] for w in watch]
    assert "DHC" in tickers and "BCM" in tickers
