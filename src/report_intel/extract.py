# -*- coding: utf-8 -*-
"""Trích xuất thông tin và dữ liệu từ báo cáo phân tích đã tải.

Nguyên tắc: chỉ ghi lại điều đọc được trong tài liệu, kèm nguồn gốc (provenance).
Trường nào không đọc được thì để trống và ghi vào ``data_gaps`` — không suy đoán,
không bịa số. Trích đoạn câu ngắn chỉ để đối soát nội bộ, không đưa nguyên văn
lên báo cáo xuất bản.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from statistics import median
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree

from .downloader_core import normalize_text

RATING_PATTERNS = [
    r"khuyến\s*nghị\s*[:：]?\s*(mua|khả\s*quan|trung\s*lập|nắm\s*giữ|giữ|bán|tích\s*lũy|theo\s*dõi|tăng\s*tỷ\s*trọng|giảm\s*tỷ\s*trọng)",
    r"giá\s*trị\s*hợp\s*lý\s*[0-9][0-9\.,]*\s*(mua|khả\s*quan|trung\s*lập|nắm\s*giữ|tích\s*lũy|theo\s*dõi)",
    r"(?m)^\s*(MUA|KHẢ QUAN|TRUNG LẬP|NẮM GIỮ|TÍCH LŨY|THEO DÕI|BÁN)\s*$",
    r"(tăng\s*tỷ\s*trọng|giảm\s*tỷ\s*trọng)\s*khuyến\s*nghị",
    r"\(bc\s*cập\s*nhật\)\s*(tăng\s*tỷ\s*trọng|giảm\s*tỷ\s*trọng|mua|khả\s*quan|trung\s*lập|nắm\s*giữ|theo\s*dõi)",
    r"\b(trading\s*buy|buy|add|outperform|overweight|hold|neutral|reduce|underperform|sell)\b",
]
TARGET_PATTERNS = [
    r"(?:giá\s*mục\s*tiêu|target\s*price|fair\s*value|giá\s*trị\s*hợp\s*lý|giá\s*hợp\s*lý|định\s*giá)\s*(?:12\s*tháng|cuối\s*(?:năm\s*)?\d{4}|năm\s*\d{4})?\s*(?:[:：=]|là|ở\s*mức|đạt|xuống|lên)?\s*([0-9][0-9\.,]{2,10})\s*(?:đồng|vnd|vnđ|/cp|đ/cp)?",
    r"(?:target\s*price|giá\s*mục\s*tiêu)[^.]{0,40}?(?:vnd|vnđ)\s*\)?\s*[:：]?\s*([0-9][0-9\.,]{2,10})",
    r"giá\s*trị\s*hợp\s*lý[^.]{0,60}?là\s*([0-9][0-9\.,]{2,10})\s*đồng",
    r"(?:giá\s*mục\s*tiêu|target\s*price)\s*\(?\s*(?:vnd|vnđ)\s*\)?\s*([0-9][0-9\.,]{2,10})",
    r"([0-9][0-9\.,]{2,10})\s*(?:đồng|vnd)?\s*/\s*cp\b[^.]{0,60}(?:upside|tiềm\s*năng|tương\s*ứng)",
]
CURRENT_PRICE_PATTERNS = [
    r"(?:giá\s*hiện\s*tại|thị\s*giá|giá\s*đóng\s*cửa|current\s*price)\s*(?:[:：=]|là|ở\s*mức)?\s*([0-9][0-9\.,]{2,10})\s*(?:đồng|vnd|/cp)?",
]
UPSIDE_PATTERNS = [
    r"(?:upside|tiềm\s*năng\s*tăng\s*giá|dư\s*địa\s*tăng(?:\s*giá)?|tỷ\s*suất\s*sinh\s*lời\s*kỳ\s*vọng|expected\s*return)\s*(?:[:：=]|khoảng|là|đạt)?\s*([+-]?\d+(?:[.,]\d+)?)\s*%",
    r"([+-]?\d+(?:[.,]\d+)?)\s*%\s*(?:upside|tiềm\s*năng\s*tăng)",
]

# Chỉ tiêu dự phóng / tài chính cần bắt theo dòng bảng.
METRIC_KEYWORDS = {
    "doanh_thu": ["doanh thu thuần", "doanh thu"],
    "loi_nhuan_sau_thue": ["lợi nhuận sau thuế", "lnst", "lãi ròng", "lợi nhuận ròng"],
    "loi_nhuan_truoc_thue": ["lợi nhuận trước thuế", "lntt"],
    "eps": ["eps"],
    "pe": ["p/e"],
    "pb": ["p/b"],
    "roe": ["roe"],
    "roa": ["roa"],
    "bien_gop": ["biên lợi nhuận gộp", "biên gộp", "gross margin"],
    "co_tuc": ["cổ tức", "dividend yield", "tỷ suất cổ tức"],
    "von_hoa": ["vốn hóa", "market cap"],
    "ebitda": ["ebitda"],
}

DRIVER_KEYWORDS = ["động lực", "hưởng lợi", "tăng trưởng nhờ", "được hỗ trợ", "catalyst",
                   "chất xúc tác", "bàn giao", "mở rộng công suất", "thị phần", "backlog"]
RISK_KEYWORDS = ["rủi ro", "áp lực", "suy giảm", "biến động giá", "chi phí đầu vào",
                 "nợ vay", "pha loãng", "cạnh tranh gay gắt"]
SECTION_KEYWORDS = {
    "luan_diem": ["luận điểm", "investment thesis", "quan điểm đầu tư"],
    "ket_qua_kinh_doanh": ["kết quả kinh doanh", "kqkd", "cập nhật kết quả"],
    "du_phong": ["dự phóng", "dự báo", "forecast", "ước tính"],
    "dinh_gia": ["định giá", "valuation", "dcf", "sotp", "rnav"],
    "rui_ro": ["rủi ro", "risk"],
    "khuyen_nghi": ["khuyến nghị", "recommendation"],
    "nganh": ["ngành", "sector", "thị trường"],
}


def parse_vn_number(raw: str) -> Optional[float]:
    """Đọc số kiểu Việt Nam: 36.000 / 1.234,5 / 36,5. Trả None nếu không chắc."""
    s = (raw or "").strip().replace(" ", "")
    if not s:
        return None
    try:
        if "," in s and "." in s:            # 1.234,5
            return float(s.replace(".", "").replace(",", "."))
        if "," in s:                          # 36,5 hoặc 36,000 (nghìn kiểu Anh)
            head, _, tail = s.partition(",")
            if len(tail) == 3 and tail.isdigit() and len(head) <= 3:
                return float(head + tail)
            return float(s.replace(",", "."))
        if s.count(".") >= 1:                 # 36.000 hoặc 5.8
            head, _, tail = s.rpartition(".")
            if len(tail) == 3 and tail.isdigit():
                return float(s.replace(".", ""))
            return float(s)
        return float(s)
    except ValueError:
        return None


def _price_to_vnd(value: Optional[float]) -> Optional[float]:
    """Giá cổ phiếu VN thường ghi 36.000 đồng hoặc 36 nghìn đồng.

    Giá trị < 1.000 gần như chắc chắn là nghìn đồng/cp -> nhân 1.000.
    Giá trị >= 1.000 giữ nguyên. Không áp dụng cho chỉ số khác.
    """
    if value is None:
        return None
    if 0 < value < 1000:
        return value * 1000
    return value


def read_document_text(path: Path) -> Tuple[str, int, str, List[str]]:
    """Đọc text từ PDF/DOCX/XLSX/TXT. Trả (text, số trang/sheet, cách đọc, cảnh báo)."""
    warnings: List[str] = []
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except Exception:
            return "", 0, "pdf-missing-pypdf", ["Thiếu pypdf: pip install pypdf"]
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages):
            try:
                pages.append(page.extract_text() or "")
            except Exception as exc:  # một trang lỗi không giết cả file
                warnings.append(f"Trang {i + 1} không đọc được: {exc}")
                pages.append("")
        text = "\n".join(pages)
        if len(text.strip()) < 500:
            warnings.append("Text rất ít: PDF có thể là bản scan/ảnh, cần OCR trước khi trích xuất.")
        return text, len(pages), "pypdf", warnings
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(path) as zf:
                xml = zf.read("word/document.xml")
            root = ElementTree.fromstring(xml)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            paras = ["".join(t.text or "" for t in p.findall(".//w:t", ns))
                     for p in root.findall(".//w:p", ns)]
            return "\n".join(paras), 1, "docx-xml", warnings
        except Exception as exc:
            return "", 0, "docx-error", [str(exc)]
    if suffix in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except Exception:
            return "", 0, "xlsx-missing-openpyxl", ["Thiếu openpyxl"]
        wb = load_workbook(path, read_only=True, data_only=True)
        lines: List[str] = []
        for ws in wb.worksheets:
            lines.append(f"[Sheet: {ws.title}]")
            for row in ws.iter_rows(values_only=True):
                cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if cells:
                    lines.append(" | ".join(cells))
        return "\n".join(lines), len(wb.worksheets), "openpyxl", warnings
    if suffix in (".txt", ".md", ".csv"):
        return path.read_text(encoding="utf-8", errors="ignore"), 1, "text", warnings
    return "", 0, "unsupported", [f"Chưa hỗ trợ trích xuất {suffix}; file vẫn được lưu trong kho."]


def split_sentences(text: str) -> List[str]:
    flat = normalize_text(text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ỹ0-9])", flat)
    return [p.strip() for p in parts if len(p.strip()) >= 25]


def _first_match(patterns: List[str], text: str) -> str:
    for pat in patterns:
        m = re.search(pat, text, flags=re.I)
        if m:
            return normalize_text(m.group(1))
    return ""


def extract_forecast_lines(text: str, max_per_metric: int = 4) -> Dict[str, List[Dict[str, object]]]:
    """Bắt các dòng bảng chứa chỉ tiêu + số + năm. Giữ nguyên dòng để đối soát."""
    out: Dict[str, List[Dict[str, object]]] = {}
    candidates: List[str] = []
    for raw_line in text.splitlines():
        line = normalize_text(raw_line)
        if len(line) > 300:
            # Đoạn văn dài trên một dòng: tách câu để vẫn bắt được chỉ tiêu.
            candidates.extend(split_sentences(line))
        elif line:
            candidates.append(line)
    for line in candidates:
        if len(line) < 8 or len(line) > 300:
            continue
        low = line.lower()
        numbers = re.findall(r"[+-]?\d[\d\.,]*\s*%?", line)
        if len(numbers) < 1:
            continue
        years = sorted(set(re.findall(r"\b20(?:2[3-9]|3[0-5])[FAE]?\b", line)))
        for metric, keywords in METRIC_KEYWORDS.items():
            if any(k in low for k in keywords):
                bucket = out.setdefault(metric, [])
                if len(bucket) < max_per_metric and all(b["line"] != line for b in bucket):
                    bucket.append({"line": line, "numbers": numbers[:12], "years": years})
                break
    return out


def extract_signal_sentences(text: str, keywords: List[str], limit: int = 8) -> List[str]:
    hits: List[str] = []
    for sent in split_sentences(text):
        low = sent.lower()
        if any(k in low for k in keywords):
            clipped = sent[:320].rstrip()
            if clipped not in hits:
                hits.append(clipped)
        if len(hits) >= limit:
            break
    return hits


def extract_headings(text: str, limit: int = 40) -> List[str]:
    headings: List[str] = []
    for raw in text.splitlines():
        line = normalize_text(raw)
        if not (4 <= len(line) <= 90):
            continue
        is_numbered = bool(re.match(r"^(\d+[\.\)]|[IVX]{1,4}[\.\)])\s+\S", line))
        is_caps = line.upper() == line and any(c.isalpha() for c in line)
        ends_sentence = line.endswith((".", ",", ";", ":"))
        if (is_numbered or is_caps) and not ends_sentence and line not in headings:
            headings.append(line)
        if len(headings) >= limit:
            break
    return headings


def extract_report(text: str, title: str = "") -> Dict[str, object]:
    """Trích xuất một báo cáo thành dict JSON-serializable."""
    flat = normalize_text(f"{title}\n{text}")
    rating_raw = _first_match(RATING_PATTERNS, flat)
    rating = normalize_text(rating_raw).title() if rating_raw else ""

    target = _price_to_vnd(parse_vn_number(_first_match(TARGET_PATTERNS, flat)))
    current = _price_to_vnd(parse_vn_number(_first_match(CURRENT_PRICE_PATTERNS, flat)))
    upside_stated = parse_vn_number(_first_match(UPSIDE_PATTERNS, flat))
    upside_computed = None
    if target and current and current > 0:
        upside_computed = round((target / current - 1) * 100, 2)

    forecast = extract_forecast_lines(text)
    sections = {
        name: any(k in flat.lower() for k in kws)
        for name, kws in SECTION_KEYWORDS.items()
    }
    gaps: List[str] = []
    if not rating:
        gaps.append("Không đọc được khuyến nghị.")
    if target is None:
        gaps.append("Không đọc được giá mục tiêu (có thể nằm trong ảnh/bảng scan).")
    if current is None:
        gaps.append("Không đọc được thị giá tại ngày báo cáo.")
    if not forecast:
        gaps.append("Không bắt được dòng dự phóng tài chính nào.")
    if len(flat) < 1500:
        gaps.append("Text trích xuất quá ngắn, độ tin cậy thấp.")

    return {
        "rating": rating,
        "target_price_vnd": target,
        "current_price_vnd": current,
        "upside_stated_pct": upside_stated,
        "upside_computed_pct": upside_computed,
        "forecast_lines": forecast,
        "driver_signals": extract_signal_sentences(text, DRIVER_KEYWORDS),
        "risk_signals": extract_signal_sentences(text, RISK_KEYWORDS),
        "headings": extract_headings(text),
        "sections_present": sections,
        "text_chars": len(flat),
        "data_gaps": gaps,
        "note": ("Số liệu là của báo cáo nguồn, dùng làm tham chiếu đối soát. "
                 "Không sao chép giá mục tiêu/khuyến nghị thành quan điểm nhà; "
                 "không nêu tên công ty chứng khoán nguồn trên slide xuất bản."),
    }


def consensus_summary(reports: List[Dict[str, object]]) -> Dict[str, object]:
    """Tổng hợp tham chiếu bên ngoài: khoảng giá mục tiêu, khuyến nghị, độ mới."""
    targets = [float(r["target_price_vnd"]) for r in reports if r.get("target_price_vnd")]
    ratings: Dict[str, int] = {}
    for r in reports:
        if r.get("rating"):
            ratings[str(r["rating"])] = ratings.get(str(r["rating"]), 0) + 1
    dates = sorted(str(r.get("report_date") or "") for r in reports if r.get("report_date"))
    return {
        "report_count": len(reports),
        "target_count": len(targets),
        "target_min_vnd": min(targets) if targets else None,
        "target_median_vnd": median(targets) if targets else None,
        "target_max_vnd": max(targets) if targets else None,
        "ratings": ratings,
        "latest_report_date": dates[-1] if dates else "",
        "oldest_report_date": dates[0] if dates else "",
    }
