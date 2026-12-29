# -*- coding: utf-8 -*-
"""Học giọng văn phân tích từ báo cáo đã tải — học *cách viết*, không sao chép chữ.

Module đo dấu vân tay phong cách (style fingerprint): độ dài câu, mật độ số liệu,
từ nối nhân quả, mức độ khẳng định/phòng thủ, trình tự cấu trúc. Đầu ra là hồ sơ
giọng văn trừu tượng + khung câu có chỗ trống để viết lại bằng số liệu của mình.
Không lưu đoạn văn nguyên văn dài, không học giá mục tiêu hay khuyến nghị của
báo cáo nguồn.
"""
from __future__ import annotations

import re
from statistics import mean, median
from typing import Dict, List

from .downloader_core import normalize_text
from .extract import extract_headings, split_sentences

CAUSAL_CONNECTORS = ["do đó", "vì vậy", "nhờ đó", "tuy nhiên", "trong khi đó", "mặt khác",
                     "đặc biệt", "đáng chú ý", "theo đó", "kết quả là", "dẫn đến",
                     "hỗ trợ bởi", "gây áp lực", "bù đắp", "ngược lại"]
CONCLUSION_MARKERS = ["chúng tôi cho rằng", "chúng tôi kỳ vọng", "chúng tôi đánh giá",
                      "chúng tôi dự báo", "chúng tôi ước tính", "theo chúng tôi",
                      "quan điểm của chúng tôi", "chúng tôi tin rằng"]
HEDGING_MARKERS = ["có thể", "khả năng", "dự kiến", "ước tính", "khoảng", "tương đối",
                   "phụ thuộc", "nếu", "trường hợp"]
ASSERTIVE_MARKERS = ["chắc chắn", "rõ ràng", "đáng kể", "mạnh mẽ", "vượt trội",
                     "dẫn đầu", "bền vững", "ấn tượng"]
STRUCTURE_FLOW = [
    ("khuyen_nghi", ["khuyến nghị", "giá mục tiêu", "recommendation"]),
    ("luan_diem", ["luận điểm", "thesis", "quan điểm"]),
    ("ket_qua", ["kết quả kinh doanh", "kqkd", "cập nhật"]),
    ("nganh_thi_truong", ["ngành", "thị trường", "sector"]),
    ("du_phong", ["dự phóng", "dự báo", "forecast"]),
    ("dinh_gia", ["định giá", "valuation", "dcf"]),
    ("rui_ro", ["rủi ro", "risk"]),
    ("phu_luc", ["phụ lục", "appendix", "báo cáo tài chính"]),
]


def _per_1000(count: int, words: int) -> float:
    return round(count * 1000 / words, 2) if words else 0.0


def style_metrics(text: str) -> Dict[str, object]:
    flat = normalize_text(text)
    words = flat.split()
    sentences = split_sentences(text)
    sent_words = [len(s.split()) for s in sentences] or [0]
    low = flat.lower()

    def count_markers(markers: List[str]) -> int:
        return sum(low.count(m) for m in markers)

    headings = extract_headings(text)
    flow: List[str] = []
    heading_blob = " | ".join(headings).lower()
    for name, kws in STRUCTURE_FLOW:
        if any(k in heading_blob or k in low for k in kws):
            flow.append(name)

    paragraphs = [p for p in re.split(r"\n\s*\n", text) if len(normalize_text(p)) > 80]
    return {
        "words": len(words),
        "sentences": len(sentences),
        "avg_sentence_words": round(mean(sent_words), 1),
        "median_sentence_words": median(sent_words),
        "pct_sentences_with_number": round(
            100 * sum(1 for s in sentences if re.search(r"\d", s)) / max(len(sentences), 1), 1),
        "causal_connectors_per_1000w": _per_1000(count_markers(CAUSAL_CONNECTORS), len(words)),
        "top_causal_connectors": sorted(
            ((m, low.count(m)) for m in CAUSAL_CONNECTORS if low.count(m)),
            key=lambda x: -x[1])[:6],
        "conclusion_markers_per_1000w": _per_1000(count_markers(CONCLUSION_MARKERS), len(words)),
        "hedging_per_1000w": _per_1000(count_markers(HEDGING_MARKERS), len(words)),
        "assertive_per_1000w": _per_1000(count_markers(ASSERTIVE_MARKERS), len(words)),
        "avg_paragraph_chars": round(mean([len(p) for p in paragraphs]), 0) if paragraphs else 0,
        "heading_count": len(headings),
        "structure_flow": flow,
    }


def aggregate_metrics(metrics_list: List[Dict[str, object]]) -> Dict[str, object]:
    if not metrics_list:
        return {}
    numeric_keys = ["avg_sentence_words", "median_sentence_words", "pct_sentences_with_number",
                    "causal_connectors_per_1000w", "conclusion_markers_per_1000w",
                    "hedging_per_1000w", "assertive_per_1000w", "avg_paragraph_chars"]
    agg: Dict[str, object] = {"reports_measured": len(metrics_list)}
    for key in numeric_keys:
        vals = [float(m[key]) for m in metrics_list if m.get(key) is not None]
        agg[key] = round(median(vals), 2) if vals else None
    connector_totals: Dict[str, int] = {}
    for m in metrics_list:
        for name, count in m.get("top_causal_connectors", []):  # type: ignore[union-attr]
            connector_totals[name] = connector_totals.get(name, 0) + int(count)
    agg["top_causal_connectors"] = sorted(connector_totals.items(), key=lambda x: -x[1])[:8]
    flow_counts: Dict[str, int] = {}
    for m in metrics_list:
        for step in m.get("structure_flow", []):  # type: ignore[union-attr]
            flow_counts[step] = flow_counts.get(step, 0) + 1
    agg["structure_presence"] = {
        step: f"{flow_counts.get(step, 0)}/{len(metrics_list)}" for step, _ in STRUCTURE_FLOW
    }
    return agg


def _fmt(value: object, suffix: str = "") -> str:
    return f"{value}{suffix}" if value is not None else "chưa đo được"


def render_voice_profile(scope: str, agg: Dict[str, object]) -> str:
    """Hồ sơ giọng văn trừu tượng, sẵn sàng đưa cho AI/người viết dùng lại."""
    connectors = ", ".join(f"“{n}” ({c})" for n, c in agg.get("top_causal_connectors", [])) or "chưa đủ dữ liệu"
    presence = agg.get("structure_presence", {})
    flow_line = " → ".join(
        f"{step} ({presence.get(step, '0')})" for step, _ in STRUCTURE_FLOW) if presence else "chưa đủ dữ liệu"
    return f"""# Hồ sơ giọng văn phân tích — {scope}

> Học từ {agg.get('reports_measured', 0)} báo cáo đã tải. Đây là dấu vân tay
> phong cách trừu tượng: học cách lập luận và trình bày, không sao chép câu chữ,
> giá mục tiêu hay khuyến nghị của báo cáo nguồn.

## Dấu vân tay đo được (trung vị)

- Độ dài câu: trung bình {_fmt(agg.get('avg_sentence_words'))} từ, trung vị {_fmt(agg.get('median_sentence_words'))} từ.
- Mật độ số liệu: {_fmt(agg.get('pct_sentences_with_number'), '%')} số câu có chứa số.
- Từ nối nhân quả: {_fmt(agg.get('causal_connectors_per_1000w'))} lần/1.000 từ. Hay gặp: {connectors}.
- Dấu hiệu kết luận chủ động (“chúng tôi cho rằng/kỳ vọng…”): {_fmt(agg.get('conclusion_markers_per_1000w'))} lần/1.000 từ.
- Mức phòng thủ (“có thể, dự kiến, khoảng…”): {_fmt(agg.get('hedging_per_1000w'))} lần/1.000 từ.
- Mức khẳng định (“rõ ràng, đáng kể, dẫn đầu…”): {_fmt(agg.get('assertive_per_1000w'))} lần/1.000 từ.
- Độ dài đoạn văn trung bình: {_fmt(agg.get('avg_paragraph_chars'))} ký tự.

## Trình tự cấu trúc thường gặp

{flow_line}

## Cách viết rút ra để áp dụng (viết lại bằng số liệu của mình)

1. Mở bằng kết luận có số: quan điểm + con số neo + điều kiện, rồi mới chứng minh.
2. Mỗi luận điểm đi theo chuỗi: hiện tượng → nguyên nhân → số liệu → hệ quả đầu tư → điều cần theo dõi.
3. Số liệu phải có mốc so sánh: YoY/QoQ, so với kế hoạch, so với định giá lịch sử hoặc cùng ngành.
4. Phân biệt rõ thực tế / dự phóng / giả định; dự phóng ghi rõ năm và điều kiện.
5. Rủi ro đặt ở phần riêng, nêu ngưỡng kích hoạt cụ thể thay vì cảnh báo chung chung.
6. Câu ngắn, một ý một câu; từ nối nhân quả dùng để nối logic, không trang trí.

## Khung câu trừu tượng (điền số liệu của mình, không chép báo cáo nguồn)

- “[Mã] đang giao dịch ở [P/E, P/B] so với [mốc lịch sử/cùng ngành], trong khi [chỉ tiêu] dự kiến [tăng/giảm] [x]% YoY nhờ [động lực].”
- “Điểm quyết định không nằm ở [yếu tố bề mặt] mà ở [biến số cốt lõi]: nếu [điều kiện] xảy ra, [hệ quả lên lợi nhuận/dòng tiền].”
- “Chúng tôi kỳ vọng [chỉ tiêu năm] đạt [số], tương ứng [tăng trưởng], với giả định [giả định then chốt]; ngưỡng cần theo dõi là [ngưỡng].”
- “Rủi ro chính là [rủi ro] khi [điều kiện kích hoạt]; khi đó [tác động định lượng nếu có].”

## Không học / không dùng lại

- Không sao chép nguyên văn đoạn văn, tiêu đề hay cấu trúc độc quyền của một báo cáo cụ thể.
- Không lấy giá mục tiêu, khuyến nghị của nguồn làm quan điểm nhà; chỉ dùng làm khoảng tham chiếu đối soát.
- Không nêu tên công ty chứng khoán nguồn trên slide/báo cáo xuất bản.
- Không biến từ ngữ khẳng định thành cam kết lợi nhuận; mọi dự phóng phải kèm giả định và rủi ro.
"""
