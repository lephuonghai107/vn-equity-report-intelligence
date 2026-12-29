# -*- coding: utf-8 -*-
"""
CafeF Report Downloader 2026 - Tkinter
Tự động tải báo cáo phân tích CafeF mục: Cập nhật doanh nghiệp - Khuyến nghị
và chia thư mục theo mã cổ phiếu.

Tính năng chính
- Crawl danh sách báo cáo theo trang.
- Lọc năm 2026 / khoảng ngày tùy chọn.
- Tự nhận diện mã cổ phiếu từ tiêu đề + mô tả.
- Tải file PDF/Word/Excel nếu tìm thấy link download.
- Chia thư mục: output/YYYY/TICKER/...
- Lưu metadata vào SQLite + CSV + Excel.
- Lưu cache SQLite để lần sau chỉ tải báo cáo mới, bỏ qua report_url đã xử lý.
- Tổng hợp số lượng báo cáo theo từng mã ngay trên giao diện và trong file Excel metadata.
- Bắt trực tiếp link từ nút Tải về trên listing CafeF để tải đúng file từng mã.
- Có giao diện Tkinter: Start/Stop, bảng kết quả, lọc mã, mở thư mục.

Cài thư viện:
    python -m pip install -U requests beautifulsoup4 pandas openpyxl lxml

Nếu CafeF đổi cơ chế tải file sang JS/click động, cài thêm Selenium:
    python -m pip install -U selenium webdriver-manager

Lưu ý pháp lý/kỹ thuật:
- Dùng delay mặc định để tránh gửi request quá dày.
- Chỉ tải tài liệu công khai; không vượt CAPTCHA, đăng nhập, paywall hoặc cơ chế chống truy cập.
"""

from __future__ import annotations

import csv
import hashlib
import os
import queue
import re
import sqlite3
import sys
import threading
import time
import traceback
import webbrowser
from dataclasses import dataclass, asdict
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import requests
    import urllib3
    try:
        import certifi
    except Exception:
        certifi = None
    from bs4 import BeautifulSoup
except Exception as exc:  # pragma: no cover
    raise SystemExit(
        "Thiếu thư viện requests/beautifulsoup4. Cài bằng: "
        "python -m pip install -U requests beautifulsoup4 lxml"
    ) from exc

BASE_URL = "https://cafef.vn/du-lieu/phan-tich-bao-cao/cap-nhat-doanh-nghiep-khuyen-nghi.chn"
VIETSTOCK_BASE_URL = "https://finance.vietstock.vn/bao-cao-phan-tich/phan-tich-doanh-nghiep"
CAFEEF_HOST = "cafef.vn"
DEFAULT_START = "01/01/2026"
DEFAULT_END = "31/12/2026"
DEFAULT_CACHE_STOP_LIMIT = 50

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

# Các token dễ bị nhận nhầm là mã chứng khoán trong tiêu đề/mô tả
BLACKLIST_TICKERS = {
    "AI", "LN", "LNTT", "LNST", "YOY", "QOQ", "CTCK", "VCBS", "MBS", "SSI",
    "VN", "ETF", "GDP", "CPI", "USD", "VND", "HNX", "HOSE", "UPCOM", "PDF",
    "CEO", "CFO", "CAGR", "ROE", "ROA", "NIM", "NPL", "CASA", "FMCG",
    "FIRST", "KHẢ", "QUAN", "CẬP", "NHẬT", "ĐHCĐ", "BCPT", "EPS", "PE", "PB",
}

# Danh sách mã phổ biến để tăng độ chính xác nếu không có tickers.txt
COMMON_VN_TICKERS = {
    "AAA", "ACB", "ACV", "ANV", "AST", "BCM", "BID", "BMP", "BSR", "BVH",
    "CII", "CMG", "CRE", "CTD", "CTG", "CTR", "DBC", "DCM", "DGC", "DGW",
    "DHA", "DIG", "DPM", "DRC", "DXG", "EIB", "FPT", "FRT", "GAS", "GEX",
    "GMD", "GVR", "HAG", "HAH", "HCM", "HDG", "HDB", "HPG", "HSG", "IDC",
    "IMP", "KBC", "KDH", "LPB", "MBB", "MBS", "MCH", "MSB", "MSH", "MSN",
    "MWG", "NLG", "NKG", "NT2", "OCB", "PAN", "PC1", "PDR", "PET", "PHR",
    "PLX", "PNJ", "POW", "PVD", "PVT", "REE", "SAB", "SBT", "SHB", "SIP",
    "SSB", "SSI", "STB", "SZC", "TCB", "TCH", "TLG", "TPB", "VCB", "VCG",
    "VCI", "VGC", "VHC", "VHM", "VIB", "VIC", "VJC", "VND", "VNM", "VPB",
    "VPI", "VRE", "VSC", "VTP", "VIX", "VDS", "YEG", "DDV",
}

DATE_PATTERNS = [
    "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y",
]

DOWNLOAD_EXTS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar")
# Asset ảnh/icon của CafeF không phải file báo cáo. Trước đây nút "Tải về"
# đôi khi trả về icon Vector.png, khiến app lưu nhầm thành .bin 1KB.
ASSET_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico")
TRACK_DOWNLOAD_API = "https://apiweb.cafef.vn/api/v1/StockPrice/AnalysisReport/track-download"

# SSL handling: fix lỗi CERTIFICATE_VERIFY_FAILED khi máy thiếu CA hoặc dùng proxy nội bộ.
DEFAULT_SSL_INSECURE = True
try:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass


@dataclass
class ReportItem:
    title: str
    report_url: str
    date_text: str = ""
    report_date: str = ""
    source: str = ""
    summary: str = ""
    ticker: str = "UNKNOWN"
    download_url: str = ""
    local_file: str = ""
    status: str = "PENDING"
    error: str = ""


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()



def _clean_candidate_url(raw: str, base_url: str = "") -> str:
    """Chuẩn hoá URL lấy từ HTML/JS; loại asset icon ảnh không phải báo cáo."""
    raw = (raw or "").strip().strip("'\"")
    if not raw or raw == "#":
        return ""
    raw = raw.replace("\\/", "/").replace("&amp;", "&")
    low = raw.lower()
    if low.startswith("javascript:") and not re.search(r"['\"](/|https?://)", raw, flags=re.I):
        return ""
    if raw.startswith("/Images/Uploaded/DuLieuDownload/"):
        u = "https://cafefnew.mediacdn.vn" + raw
    else:
        u = urljoin(base_url, raw) if base_url else raw
    path = urlparse(u).path.lower()
    if any(path.endswith(ext) for ext in ASSET_EXTS):
        return ""
    if not (any(path.endswith(ext) for ext in DOWNLOAD_EXTS) or any(k in u.lower() for k in ("dulieudownload", "phantichbaocao", "download", "attachment"))):
        return ""
    return u


def extract_report_file_urls_from_text(text: str, base_url: str = "") -> List[str]:
    """Bắt link file báo cáo thật, nhất là cafefnew.mediacdn.vn/.../PhanTichBaoCao/*.pdf."""
    found: List[str] = []
    blob = (text or "").replace("\\/", "/").replace("&amp;", "&")

    patterns = [
        r"https?://cafefnew\.mediacdn\.vn/Images/Uploaded/DuLieuDownload/PhanTichBaoCao/[^\s\"'<>]+?\.(?:pdf|docx?|xlsx?|zip|rar)",
        r"https?://[^\s\"'<>]+?\.(?:pdf|docx?|xlsx?|zip|rar)",
        r"/Images/Uploaded/DuLieuDownload/PhanTichBaoCao/[^\s\"'<>]+?\.(?:pdf|docx?|xlsx?|zip|rar)",
    ]
    for pat in patterns:
        for m in re.findall(pat, blob, flags=re.I):
            # Nếu relative path là một phần của URL tuyệt đối đã bắt ở pattern trước thì bỏ qua.
            if m.startswith("/Images/Uploaded/"):
                pos = blob.find(m)
                if pos >= 0 and "://" in blob[max(0, pos - 40):pos]:
                    continue
            u = _clean_candidate_url(m, base_url)
            if u and u not in found:
                found.append(u)
    return found

def track_cafef_download(session: requests.Session, file_url: str, report_url: str = "") -> None:
    """Gọi API track-download của CafeF ở chế độ best-effort.

    API này thường dùng để ghi nhận lượt tải khi người dùng bấm nút "Tải về".
    Không phụ thuộc kết quả API để lưu file; file hợp lệ vẫn được tải trực tiếp từ media CDN.
    """
    if not file_url:
        return
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "Origin": "https://cafef.vn",
        "Referer": report_url or "https://cafef.vn/du-lieu/phan-tich-bao-cao.chn",
    }
    payloads = [
        {"url": file_url, "reportUrl": report_url},
        {"downloadUrl": file_url, "reportUrl": report_url},
        {"fileUrl": file_url, "reportUrl": report_url},
    ]
    for payload in payloads:
        try:
            session.post(TRACK_DOWNLOAD_API, json=payload, headers=headers, timeout=8, verify=False)
            return
        except Exception:
            pass


def safe_filename(name: str, max_len: int = 130) -> str:
    name = normalize_text(name)
    name = re.sub(r"[\\/:*?\"<>|]+", "-", name)
    name = re.sub(r"\s+", " ", name).strip(" .-")
    return name[:max_len] or "report"


def parse_vn_date(text: str) -> Optional[date]:
    text = normalize_text(text)
    if not text:
        return None
    m = re.search(r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\.\d{1,2}\.\d{4})", text)
    if not m:
        return None
    raw = m.group(1)
    for fmt in DATE_PATTERNS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    return None


def date_to_iso(d: Optional[date]) -> str:
    return d.isoformat() if d else ""


def load_ticker_universe(output_dir: Path) -> set:
    """Có thể tạo file tickers.txt cùng thư mục output, mỗi dòng một mã, để tăng độ chính xác."""
    tickers = set(COMMON_VN_TICKERS)
    for p in [Path("tickers.txt"), output_dir / "tickers.txt"]:
        if p.exists():
            try:
                for line in p.read_text(encoding="utf-8").splitlines():
                    code = line.strip().upper()
                    if re.fullmatch(r"[A-Z]{2,5}", code):
                        tickers.add(code)
            except Exception:
                pass
    return tickers


def extract_ticker(title: str, summary: str = "", ticker_universe: Optional[set] = None) -> str:
    ticker_universe = ticker_universe or COMMON_VN_TICKERS
    title_u = normalize_text(title).upper()
    summary_u = normalize_text(summary).upper()

    # 1) Mã ở đầu tiêu đề: MBB - ..., PAN: ..., Cập nhật nhanh KBC ...
    patterns = [
        r"^\s*([A-Z]{2,5})\s*[-–—:]",
        r"\b(?:CẬP NHẬT NHANH|CẬP NHẬT|LỰA CHỌN CỦA TUẦN)\s+([A-Z]{2,5})\b",
        r"\b([A-Z]{2,5})\s*[-–—:]",
    ]
    for pat in patterns:
        m = re.search(pat, title_u)
        if m:
            code = m.group(1)
            if code not in BLACKLIST_TICKERS and (code in ticker_universe or len(code) == 3):
                return code

    # 2) Quét tiêu đề trước, sau đó mô tả; ưu tiên mã có trong universe
    candidates: List[str] = []
    for text in [title_u, summary_u]:
        for code in re.findall(r"\b[A-Z]{2,5}\b", text):
            if code in BLACKLIST_TICKERS:
                continue
            if code in ticker_universe:
                candidates.append(code)
    if candidates:
        return candidates[0]

    # 3) Fallback: mã 3 ký tự trong tiêu đề/mô tả, loại blacklist
    for text in [title_u, summary_u]:
        for code in re.findall(r"\b[A-Z]{3}\b", text):
            if code not in BLACKLIST_TICKERS:
                return code

    return "UNKNOWN"


def make_session(timeout: int = 30, insecure_ssl: bool = DEFAULT_SSL_INSECURE) -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "vi,en-US;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    })
    s.request_timeout = timeout  # type: ignore[attr-defined]
    s.insecure_ssl = insecure_ssl  # type: ignore[attr-defined]
    # Ưu tiên CA bundle của certifi để sửa lỗi thiếu root CA trên Windows.
    if certifi is not None:
        s.verify = certifi.where()
    return s


def _is_ssl_cert_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return (
        "ssl" in msg
        and (
            "certificate_verify_failed" in msg
            or "unable to get local issuer certificate" in msg
            or "self signed certificate" in msg
            or "certificate verify failed" in msg
        )
    )


def http_get(session: requests.Session, url: str, timeout: Optional[int] = None) -> requests.Response:
    """GET có fallback cho lỗi SSL certificate.

    1) Thử request bình thường với CA bundle của certifi.
    2) Nếu lỗi SSL certificate và insecure_ssl=True, thử lại verify=False.
    """
    timeout = timeout or getattr(session, "request_timeout", 30)
    try:
        r = session.get(url, timeout=timeout, allow_redirects=True)
        r.raise_for_status()
        return r
    except requests.exceptions.SSLError as exc:
        if getattr(session, "insecure_ssl", False) or _is_ssl_cert_error(exc):
            r = session.get(url, timeout=timeout, allow_redirects=True, verify=False)
            r.raise_for_status()
            return r
        raise


def build_page_url(base_url: str, page: int, mode: str = "p") -> str:
    """CafeF có thể đổi tham số phân trang. Hàm này thử nhiều mode."""
    if page <= 1:
        return base_url
    parsed = urlparse(base_url)
    qs = parse_qs(parsed.query)
    if mode == "p":
        qs["p"] = [str(page)]
    elif mode == "page":
        qs["page"] = [str(page)]
    elif mode == "trang":
        # fallback dạng /trang-2.chn nếu site dùng route kiểu này
        path = parsed.path
        if path.endswith(".chn"):
            path = path[:-4] + f"/trang-{page}.chn"
        return urlunparse((parsed.scheme, parsed.netloc, path, "", urlencode(qs, doseq=True), ""))
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", urlencode(qs, doseq=True), ""))


def looks_like_report_href(href: str) -> bool:
    if not href:
        return False
    href_l = href.lower()
    return "/du-lieu/report/" in href_l and href_l.endswith(".chn") or "/du-lieu/report/" in href_l



def is_vietstock_url(url: str) -> bool:
    """Nhận diện nguồn VietstockFinance."""
    try:
        host = urlparse(url).netloc.lower()
    except Exception:
        host = ""
    return "finance.vietstock.vn" in host or ("vietstock.vn" in host and "/bao-cao-phan-tich" in (url or "").lower())


def looks_like_vietstock_report_href(href: str) -> bool:
    """Link detail báo cáo phân tích của Vietstock, ví dụ /bao-cao-phan-tich/19965/....htm"""
    if not href:
        return False
    href_l = href.lower()
    return "/bao-cao-phan-tich/" in href_l and re.search(r"/bao-cao-phan-tich/\d+/", href_l) is not None


def looks_like_vietstock_download_href(href: str) -> bool:
    """Link download PDF của Vietstock, ví dụ /downloadedoc/19965."""
    if not href:
        return False
    return "/downloadedoc/" in href.lower()


def extract_vietstock_doc_id(url_or_href: str) -> str:
    m = re.search(r"/(?:bao-cao-phan-tich|downloadedoc)/(\d+)", url_or_href or "", flags=re.I)
    return m.group(1) if m else ""


def find_vietstock_download_url(container, page_url: str, report_url: str = "") -> str:
    """Tìm link /downloadedoc/<id> trong card Vietstock."""
    candidates: List[str] = []
    for a in container.find_all("a", href=True):
        href = a.get("href", "")
        if looks_like_vietstock_download_href(href):
            u = urljoin(page_url, href)
            if u not in candidates:
                candidates.append(u)
    if candidates:
        return candidates[0]

    doc_id = extract_vietstock_doc_id(report_url)
    if doc_id:
        return urljoin(page_url, f"/downloadedoc/{doc_id}")
    return ""


def parse_vietstock_listing_page(html: str, page_url: str, ticker_universe: set) -> List[ReportItem]:
    """Parse listing VietstockFinance - Phân tích doanh nghiệp."""
    soup = BeautifulSoup(html, "lxml")
    items: Dict[str, ReportItem] = {}

    anchors = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        title = normalize_text(a.get_text(" "))
        if looks_like_vietstock_report_href(href) and title and not title.lower().startswith(("báo cáo phân tích", "phân tích doanh nghiệp")):
            anchors.append(a)

    for a in anchors:
        href = a.get("href", "")
        report_url = urljoin(page_url, href)
        title = normalize_text(a.get_text(" "))

        container = a
        for _ in range(8):
            if container.parent:
                container = container.parent
                text_block = normalize_text(container.get_text(" "))
                if re.search(r"\d{1,2}/\d{1,2}/\d{4}", text_block) and re.search(r"tải\s+về|download", text_block, flags=re.I):
                    break

        card_text = normalize_text(container.get_text(" "))
        d = parse_vn_date(card_text)

        source = ""
        m_source = re.search(r"(?:Nguồn|Source)\s*:\s*(.+?)(?:\s+Loại báo cáo|\s+Report type|\s+Nội dung tóm tắt|\s+Content summary|\s+Tải về|\s+Download|\s+\d{1,2}/\d{1,2}/\d{4}|$)", card_text, re.I)
        if m_source:
            source = normalize_text(m_source.group(1))

        summary = ""
        m_sum = re.search(r"(?:Nội dung tóm tắt|Content summary)\s*:\s*(.+?)(?:\s+Tải về|\s+Download|\s+\d{1,2}/\d{1,2}/\d{4}|$)", card_text, re.I)
        if m_sum:
            summary = normalize_text(m_sum.group(1))
        else:
            tmp = card_text.replace(title, " ")
            tmp = re.sub(r"(?:Nguồn|Source)\s*:\s*.+?(?=\s+Tải về|\s+Download|\s+\d{1,2}/\d{1,2}/\d{4}|$)", " ", tmp, flags=re.I)
            tmp = re.sub(r"(?:Loại báo cáo|Report type)\s*:\s*.+?(?=\s+Nội dung tóm tắt|\s+Content summary|\s+Tải về|\s+Download|\s+\d{1,2}/\d{1,2}/\d{4}|$)", " ", tmp, flags=re.I)
            tmp = re.sub(r"\d{1,2}/\d{1,2}/\d{4}", " ", tmp)
            tmp = re.sub(r"Tải về|Download", " ", tmp, flags=re.I)
            summary = normalize_text(tmp)

        download_url = find_vietstock_download_url(container, page_url, report_url)
        key = normalize_report_url(report_url)
        if key in items:
            continue
        items[key] = ReportItem(
            title=title,
            report_url=report_url,
            date_text=d.strftime("%d/%m/%Y") if d else "",
            report_date=date_to_iso(d),
            source=source,
            summary=summary,
            ticker=extract_ticker(title, summary, ticker_universe),
            download_url=download_url,
        )

    return list(items.values())



def extract_url_candidates_from_element(el, base_url: str) -> List[str]:
    """Lấy link tải từ nút/link CafeF: href, data-*, onclick JS hoặc URL nằm trong attribute.

    Bản sửa lỗi: không nhận icon ảnh như Vector.png; ưu tiên link file báo cáo thật
    từ cafefnew.mediacdn.vn/.../PhanTichBaoCao/*.pdf.
    """
    candidates: List[str] = []

    def add(raw: str):
        u = _clean_candidate_url(raw, base_url)
        if u and u not in candidates:
            candidates.append(u)

    for attr in ("href", "data-href", "data-url", "data-link", "data-download", "data-file"):
        val = el.get(attr)
        if val:
            add(val)

    attr_blob = " ".join(str(v) for v in (el.attrs or {}).values())

    for u in extract_report_file_urls_from_text(attr_blob, base_url):
        if u not in candidates:
            candidates.append(u)

    # Bắt các URL/path trong onclick hoặc attribute JS: window.open('/...'), location.href='...'
    for m in re.findall(r"['\"]((?:https?://|/)[^'\"]+)['\"]", attr_blob, flags=re.I):
        add(m)
    for m in re.findall(r"(https?://[^'\"\s<>]+)", attr_blob, flags=re.I):
        add(m)

    return candidates

def find_listing_download_url(container, page_url: str, report_url: str = "") -> str:
    """Tìm link từ nút 'Tải về' trong card listing của từng mã."""
    candidates: List[str] = []

    def add_all(urls: List[str]):
        for u in urls:
            ul = u.lower()
            # Tránh nhầm link detail/title là download link.
            if report_url and u.split("?")[0] == report_url.split("?")[0]:
                continue
            if u not in candidates:
                candidates.append(u)

    # Ưu tiên chính xác text Tải về.
    for el in container.find_all(["a", "button", "span", "div"], recursive=True):
        txt = normalize_text(el.get_text(" ")).lower()
        attrs = " ".join(str(v).lower() for v in (el.attrs or {}).values())
        is_download_control = (
            "tải về" in txt or txt == "tải" or
            "download" in attrs or "download" in txt or
            "file" in attrs or "bcpt" in attrs or "report" in attrs
        )
        if is_download_control:
            add_all(extract_url_candidates_from_element(el, page_url))

    # Fallback: một số site đặt link download trong thẻ <a> nhưng text nằm ở icon con.
    for a in container.find_all("a", href=True):
        href = a.get("href", "")
        href_l = href.lower()
        if any(k in href_l for k in ("download", "file", "bcpt", "reportdata", "attachment")):
            add_all(extract_url_candidates_from_element(a, page_url))

    if not candidates:
        return ""

    def score(u: str) -> Tuple[int, int]:
        ul = u.lower()
        path = urlparse(u).path.lower()
        if any(path.endswith(ext) for ext in DOWNLOAD_EXTS):
            return (0 if path.endswith(".pdf") else 1, len(u))
        if "download" in ul or "file" in ul or "bcpt" in ul or "attachment" in ul:
            return (2, len(u))
        return (8, len(u))

    candidates.sort(key=score)
    return candidates[0]

def parse_listing_page(html: str, page_url: str, ticker_universe: set) -> List[ReportItem]:
    if is_vietstock_url(page_url):
        return parse_vietstock_listing_page(html, page_url, ticker_universe)
    soup = BeautifulSoup(html, "lxml")
    items: Dict[str, ReportItem] = {}

    # Anchor detail report links are the most reliable signal.
    anchors = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        if looks_like_report_href(href):
            title = normalize_text(a.get_text(" "))
            if title and not title.lower().startswith(("báo cáo phân tích", "cập nhật doanh nghiệp")):
                anchors.append(a)

    for a in anchors:
        report_url = urljoin(page_url, a.get("href", ""))
        title = normalize_text(a.get_text(" "))
        container = a
        # Tìm vùng card cha gần nhất để lấy ngày/source/summary.
        for _ in range(6):
            if container.parent:
                container = container.parent
                text = normalize_text(container.get_text(" "))
                if re.search(r"\d{1,2}/\d{1,2}/\d{4}", text) and "Tải về" in text:
                    break
        card_text = normalize_text(container.get_text(" "))

        d = parse_vn_date(card_text)
        source = ""
        m_source = re.search(r"Nguồn\s*:\s*([^\n\r]+?)(?:\s+\d{1,2}/\d{1,2}/\d{4}|\s+Tải về|$)", card_text, re.I)
        if m_source:
            source = normalize_text(m_source.group(1))

        summary = ""
        # Lấy summary quanh card: bỏ title/source/date/tải về nếu có.
        tmp = card_text
        tmp = tmp.replace(title, " ")
        tmp = re.sub(r"Nguồn\s*:\s*[^\d]+", " ", tmp, flags=re.I)
        tmp = re.sub(r"\d{1,2}/\d{1,2}/\d{4}", " ", tmp)
        tmp = tmp.replace("Tải về", " ").replace("Tóm tắt AI", " ")
        summary = normalize_text(tmp)

        listing_download_url = find_listing_download_url(container, page_url, report_url)

        key = report_url.split("?")[0]
        items[key] = ReportItem(
            title=title,
            report_url=report_url,
            date_text=d.strftime("%d/%m/%Y") if d else "",
            report_date=date_to_iso(d),
            source=source,
            summary=summary,
            ticker=extract_ticker(title, summary, ticker_universe),
            download_url=listing_download_url,
        )

    return list(items.values())


def find_download_urls_from_detail(session: requests.Session, report_url: str) -> Tuple[List[str], str]:
    if is_vietstock_url(report_url):
        doc_id = extract_vietstock_doc_id(report_url)
        if doc_id:
            return [urljoin(report_url, f"/downloadedoc/{doc_id}")], ""
    """Trả về danh sách link tải tĩnh theo thứ tự ưu tiên.

    Một số URL CafeF nhìn giống file PDF nhưng thực tế trả về trang HTML/redirect lỗi.
    App sẽ thử lần lượt và chỉ nhận file khi qua kiểm tra magic bytes/content-type.
    """
    try:
        r = http_get(session, report_url)
    except Exception as exc:
        return [], f"Không mở được detail: {exc}"

    soup = BeautifulSoup(r.text, "lxml")
    candidates: List[str] = []

    def add_candidate(raw_url: str):
        if not raw_url:
            return
        raw_url = raw_url.strip()
        if not raw_url or raw_url == "#" or raw_url.lower().startswith("javascript:"):
            return
        u = urljoin(report_url, raw_url)
        if u not in candidates:
            candidates.append(u)

    # 1) Link có đuôi file trực tiếp.
    for tag in soup.find_all(["a", "iframe", "embed", "source"], href=True):
        href = tag.get("href", "")
        if any(href.lower().split("?")[0].endswith(ext) for ext in DOWNLOAD_EXTS):
            add_candidate(href)
    for tag in soup.find_all(["iframe", "embed", "source"], src=True):
        src = tag.get("src", "")
        if any(src.lower().split("?")[0].endswith(ext) for ext in DOWNLOAD_EXTS):
            add_candidate(src)

    # 2) Link/nút tải có text hoặc URL liên quan download/file/bcpt.
    for a in soup.find_all("a", href=True):
        txt = normalize_text(a.get_text(" ")).lower()
        href = a.get("href", "")
        href_l = href.lower()
        if "tải" in txt or "download" in href_l or "file" in href_l or "bcpt" in href_l:
            add_candidate(href)

    # 3) Regex URL file trong source HTML, ưu tiên media CDN thật của CafeF.
    for m in extract_report_file_urls_from_text(r.text, report_url):
        add_candidate(m)
    for m in re.findall(r"https?:\/\/[^\x27\"\s<>]+", r.text):
        ml = m.lower().split("?")[0]
        if any(ml.endswith(ext) for ext in DOWNLOAD_EXTS) or "download" in ml or "bcpt" in ml or "file" in ml:
            add_candidate(m)

    if not candidates:
        return [], "Không tìm thấy link tải tĩnh; bật Selenium fallback nếu cần."

    def score(u: str) -> Tuple[int, int]:
        ul = u.lower()
        path = urlparse(u).path.lower()
        if path.endswith(".pdf"):
            primary = 0
        elif any(path.endswith(ext) for ext in (".docx", ".xlsx", ".doc", ".xls")):
            primary = 1
        elif "download" in ul or "bcpt" in ul or "file" in ul:
            primary = 2
        else:
            primary = 9
        return primary, len(u)

    candidates.sort(key=score)
    return candidates, ""


def find_download_url_from_detail(session: requests.Session, report_url: str) -> Tuple[str, str]:
    """Tương thích ngược: trả về link đầu tiên trong danh sách ứng viên."""
    urls, msg = find_download_urls_from_detail(session, report_url)
    return (urls[0], "") if urls else ("", msg)

def _filename_ext_from_content_disposition(resp: requests.Response) -> str:
    cd = resp.headers.get("Content-Disposition", "") or resp.headers.get("content-disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8''|\")?([^\";]+)", cd, flags=re.I)
    if not m:
        return ""
    name = m.group(1).strip().strip('"')
    ext = Path(name).suffix.lower()
    return ext if ext in DOWNLOAD_EXTS else ""


def infer_ext_from_response(resp: requests.Response, url: str) -> str:
    ext = _filename_ext_from_content_disposition(resp)
    if ext:
        return ext

    path = urlparse(resp.url or url).path.lower()
    for ext in DOWNLOAD_EXTS:
        if path.endswith(ext):
            return ext

    ctype = resp.headers.get("Content-Type", "").lower()
    if "pdf" in ctype:
        return ".pdf"
    if "word" in ctype or "officedocument.wordprocessingml" in ctype:
        return ".docx"
    if "excel" in ctype or "spreadsheet" in ctype:
        return ".xlsx"
    if "zip" in ctype:
        return ".zip"

    # Không đoán .pdf khi server trả HTML/octet-stream mơ hồ.
    return ".bin"


def validate_downloaded_file(path: Path, resp: Optional[requests.Response] = None) -> Tuple[bool, str]:
    """Chặn lỗi file giả PDF: server trả HTML/JSON nhưng app lưu nhầm đuôi .pdf."""
    try:
        if not path.exists():
            return False, "File không tồn tại sau khi tải."
        size = path.stat().st_size
        if size <= 0:
            return False, "File tải về rỗng 0 byte."
        head = path.read_bytes()[:4096]
        low = head.lstrip().lower()
        ctype = (resp.headers.get("Content-Type", "") if resp is not None else "").lower()

        if "text/html" in ctype or low.startswith((b"<!doctype html", b"<html", b"<head", b"<body")):
            return False, "Server trả về HTML thay vì file báo cáo; link tải tĩnh không hợp lệ hoặc cần Selenium/cookie."
        if "application/json" in ctype or low.startswith((b"{\"", b"{")):
            return False, "Server trả về JSON/API error thay vì file báo cáo."

        suffix = path.suffix.lower()
        if suffix == ".pdf" and not head.startswith(b"%PDF-"):
            return False, "File có đuôi .pdf nhưng magic bytes không phải PDF (%PDF-)."
        if suffix in {".docx", ".xlsx", ".zip"} and not head.startswith(b"PK"):
            return False, f"File có đuôi {suffix} nhưng không phải định dạng ZIP/Office Open XML hợp lệ."
        if suffix in {".doc", ".xls"} and not (head.startswith(b"\xd0\xcf\x11\xe0") or head.startswith(b"PK")):
            return False, f"File có đuôi {suffix} nhưng không phải OLE/Office hợp lệ."
        if suffix == ".rar" and not head.startswith(b"Rar!"):
            return False, "File có đuôi .rar nhưng không phải RAR hợp lệ."
        if suffix == ".bin":
            return False, "Server không trả về định dạng tài liệu hợp lệ; tránh lưu nhầm file .bin/icon/API response."
        # Chặn icon ảnh tải về từ nút Tải về, ví dụ Vector.png, PNG 1KB.
        if head.startswith((b"\x89PNG", b"GIF8", b"RIFF")) or head[:3] == b"\xff\xd8\xff":
            return False, "Server trả về file ảnh/icon thay vì báo cáo PDF/Word/Excel."
        return True, ""
    except Exception as exc:
        return False, f"Không kiểm tra được file tải về: {exc}"


def _magic_ext(path: Path) -> str:
    try:
        head = path.read_bytes()[:16]
    except Exception:
        return ""
    if head.startswith(b"%PDF-"):
        return ".pdf"
    if head.startswith(b"PK"):
        return ".zip"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return ".doc"
    if head.startswith(b"Rar!"):
        return ".rar"
    return ""


def download_file(session: requests.Session, url: str, dest: Path, referer: str = "") -> Path:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/pdf,application/octet-stream,application/vnd.ms-excel,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,*/*",
    }
    if referer:
        headers["Referer"] = referer

    def _stream(resp: requests.Response) -> Path:
        resp.raise_for_status()
        ext = infer_ext_from_response(resp, url)
        final_dest = dest
        if final_dest.suffix.lower() not in DOWNLOAD_EXTS and ext in DOWNLOAD_EXTS:
            final_dest = final_dest.with_suffix(ext)
        elif final_dest.suffix.lower() not in DOWNLOAD_EXTS:
            final_dest = final_dest.with_suffix(".bin")

        tmp = final_dest.with_suffix(final_dest.suffix + ".part")
        if tmp.exists():
            tmp.unlink()
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 64):
                if chunk:
                    f.write(chunk)

        guessed = _magic_ext(tmp)
        if final_dest.suffix.lower() == ".bin" and guessed:
            final_dest = final_dest.with_suffix(guessed)

        ok, reason = validate_downloaded_file(tmp, resp)
        if not ok:
            try:
                tmp.unlink()
            except Exception:
                pass
            raise RuntimeError(reason + f" URL: {url}")

        if final_dest.exists():
            final_dest.unlink()
        tmp.rename(final_dest)
        # Ghi nhận lượt tải theo cơ chế CafeF; lỗi API không ảnh hưởng file đã tải.
        track_cafef_download(session, url, referer)
        return final_dest

    try:
        with session.get(url, headers=headers, timeout=60, stream=True, allow_redirects=True) as r:
            return _stream(r)
    except requests.exceptions.SSLError as exc:
        if getattr(session, "insecure_ssl", False) or _is_ssl_cert_error(exc):
            with session.get(url, headers=headers, timeout=60, stream=True, allow_redirects=True, verify=False) as r:
                return _stream(r)
        raise

def init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                ticker TEXT,
                report_date TEXT,
                date_text TEXT,
                source TEXT,
                summary TEXT,
                report_url TEXT UNIQUE,
                download_url TEXT,
                local_file TEXT,
                status TEXT,
                error TEXT,
                updated_at TEXT
            )
            """
        )
        con.commit()


def upsert_db(db_path: Path, item: ReportItem) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with sqlite3.connect(db_path) as con:
        con.execute(
            """
            INSERT INTO reports
            (title,ticker,report_date,date_text,source,summary,report_url,download_url,local_file,status,error,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(report_url) DO UPDATE SET
                title=excluded.title,
                ticker=excluded.ticker,
                report_date=excluded.report_date,
                date_text=excluded.date_text,
                source=excluded.source,
                summary=excluded.summary,
                download_url=excluded.download_url,
                local_file=excluded.local_file,
                status=excluded.status,
                error=excluded.error,
                updated_at=excluded.updated_at
            """,
            (
                item.title, item.ticker, item.report_date, item.date_text, item.source,
                item.summary, item.report_url, item.download_url, item.local_file,
                item.status, item.error, now,
            ),
        )
        con.commit()




def normalize_report_url(url: str) -> str:
    """Chuẩn hoá URL detail để dùng làm cache key ổn định."""
    url = (url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))


def cached_report_item(db_path: Path, report_url: str) -> Optional[ReportItem]:
    """Trả về item đã có trong SQLite cache nếu report_url từng được xử lý.

    Không coi ERROR là cache hit để lần sau còn có thể thử tải lại.
    Các trạng thái NO_DOWNLOAD_LINK cũng được cache để tránh mở detail lặp lại vô ích.
    """
    key = normalize_report_url(report_url)
    if not key or not db_path.exists():
        return None
    try:
        with sqlite3.connect(db_path) as con:
            row = con.execute(
                """
                SELECT title,ticker,report_date,date_text,source,summary,report_url,download_url,local_file,status,error
                FROM reports
                WHERE report_url = ? OR report_url = ? OR report_url LIKE ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (report_url, key, key + "?%"),
            ).fetchone()
        if not row:
            return None
        cached = ReportItem(
            title=row[0] or "",
            ticker=row[1] or "UNKNOWN",
            report_date=row[2] or "",
            date_text=row[3] or "",
            source=row[4] or "",
            summary=row[5] or "",
            report_url=row[6] or report_url,
            download_url=row[7] or "",
            local_file=row[8] or "",
            status=row[9] or "",
            error=row[10] or "",
        )
        # Chỉ coi là cache hit nếu file đã tải hợp lệ hoặc đã tồn tại.
        # Không cache các trạng thái lỗi như INVALID_DOWNLOAD/NO_DOWNLOAD_LINK,
        # vì CafeF có thể đổi link tải hoặc lần trước app bắt nhầm icon/asset.
        status_u = cached.status.upper()
        if status_u not in {"DOWNLOADED", "DOWNLOADED_SELENIUM", "EXISTS"}:
            return None
        if cached.local_file:
            lp = Path(cached.local_file)
            if lp.exists():
                ok, _reason = validate_downloaded_file(lp, None)
                if not ok:
                    return None
        return cached
    except Exception:
        return None


def count_cached_reports(db_path: Path) -> int:
    if not db_path.exists():
        return 0
    try:
        with sqlite3.connect(db_path) as con:
            return int(con.execute("SELECT COUNT(*) FROM reports").fetchone()[0] or 0)
    except Exception:
        return 0


def summarize_reports_by_ticker(db_path: Path, output_dir: Optional[Path] = None) -> List[Dict[str, object]]:
    """Tổng hợp theo từng mã, đã khử trùng lặp và đếm file thật trên ổ đĩa.

    Cột exists trong UI được dùng để hiển thị số file hợp lệ thật sự đang tồn tại,
    không phải số lần crawler gặp trạng thái EXISTS trong log.
    """
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as con:
            rows = con.execute(
                """
                SELECT
                    COALESCE(NULLIF(ticker, ''), 'UNKNOWN') AS ticker,
                    COALESCE(status, '') AS status,
                    COALESCE(report_date, '') AS report_date,
                    COALESCE(report_url, '') AS report_url,
                    COALESCE(local_file, '') AS local_file
                FROM reports
                ORDER BY id DESC
                """
            ).fetchall()

        latest_by_key: Dict[str, Tuple[str, str, str, str, str]] = {}
        for ticker, status, report_date, report_url, local_file in rows:
            key = normalize_report_url(report_url) or str(local_file) or f"{ticker}|{report_date}|{status}"
            if key not in latest_by_key:
                latest_by_key[key] = (ticker or "UNKNOWN", status or "", report_date or "", report_url or "", local_file or "")

        summary: Dict[str, Dict[str, object]] = {}
        valid_files_by_ticker: Dict[str, set] = {}

        for ticker, status, report_date, report_url, local_file in latest_by_key.values():
            ticker = (ticker or "UNKNOWN").upper()
            row = summary.setdefault(ticker, {
                "ticker": ticker, "total": 0, "downloaded": 0, "exists": 0,
                "skipped_cache": 0, "no_download_link": 0, "error": 0, "latest_date": "",
            })
            row["total"] = int(row["total"]) + 1
            status_u = (status or "").upper()
            if status_u in ("DOWNLOADED", "DOWNLOADED_SELENIUM"):
                row["downloaded"] = int(row["downloaded"]) + 1
            elif status_u == "SKIPPED_CACHED":
                row["skipped_cache"] = int(row["skipped_cache"]) + 1
            elif status_u in ("NO_DOWNLOAD_LINK", "INVALID_DOWNLOAD"):
                row["no_download_link"] = int(row["no_download_link"]) + 1
            elif status_u == "ERROR":
                row["error"] = int(row["error"]) + 1

            if report_date and str(report_date) > str(row["latest_date"]):
                row["latest_date"] = report_date

            if local_file:
                lp = Path(local_file)
                if lp.exists():
                    ok, _reason = validate_downloaded_file(lp, None)
                    if ok:
                        valid_files_by_ticker.setdefault(ticker, set()).add(str(lp.resolve()))

        if output_dir is not None and Path(output_dir).exists():
            for year_dir in Path(output_dir).iterdir():
                if not year_dir.is_dir():
                    continue
                for ticker_dir in year_dir.iterdir():
                    if not ticker_dir.is_dir():
                        continue
                    ticker = ticker_dir.name.upper()
                    for fp in ticker_dir.iterdir():
                        if fp.is_file() and fp.suffix.lower() in DOWNLOAD_EXTS and not fp.name.endswith((".part", ".tmp", ".crdownload")):
                            ok, _reason = validate_downloaded_file(fp, None)
                            if ok:
                                valid_files_by_ticker.setdefault(ticker, set()).add(str(fp.resolve()))
                                summary.setdefault(ticker, {
                                    "ticker": ticker, "total": 0, "downloaded": 0, "exists": 0,
                                    "skipped_cache": 0, "no_download_link": 0, "error": 0, "latest_date": ""
                                })

        for ticker, files in valid_files_by_ticker.items():
            summary.setdefault(ticker, {
                "ticker": ticker, "total": 0, "downloaded": 0, "exists": 0,
                "skipped_cache": 0, "no_download_link": 0, "error": 0, "latest_date": ""
            })["exists"] = len(files)

        return sorted(summary.values(), key=lambda x: (-int(x.get("exists", 0)), -int(x.get("total", 0)), str(x.get("ticker", ""))))
    except Exception:
        return []

def export_metadata(db_path: Path, out_dir: Path) -> Tuple[Path, Optional[Path]]:
    csv_path = out_dir / "cafef_reports_2026_metadata.csv"
    xlsx_path = out_dir / "cafef_reports_2026_metadata.xlsx"
    with sqlite3.connect(db_path) as con:
        rows = con.execute(
            "SELECT ticker, report_date, title, source, status, local_file, report_url, download_url, summary, error "
            "FROM reports ORDER BY report_date DESC, ticker, title"
        ).fetchall()
        cols = ["ticker", "report_date", "title", "source", "status", "local_file", "report_url", "download_url", "summary", "error"]

    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(cols)
        writer.writerows(rows)

    try:
        import pandas as pd
        df = pd.DataFrame(rows, columns=cols)
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="reports")
            # Sheet tổng hợp theo mã: dễ đọc hơn pivot trạng thái thô.
            if not df.empty:
                summary_rows = summarize_reports_by_ticker(db_path, out_dir)
                if summary_rows:
                    summary_df = pd.DataFrame(summary_rows)
                else:
                    summary_df = df.groupby(["ticker"], dropna=False).size().reset_index(name="total")
                summary_df.to_excel(writer, index=False, sheet_name="summary_by_ticker")

                # Sheet pivot chi tiết theo trạng thái để đối soát khi cần.
                pivot = df.groupby(["ticker", "status"], dropna=False).size().reset_index(name="count")
                pivot.to_excel(writer, index=False, sheet_name="pivot_by_status")
        return csv_path, xlsx_path
    except Exception:
        return csv_path, None


def summarize_reports_by_ticker_multi(db_paths: List[Path], output_dir: Optional[Path] = None) -> List[Dict[str, object]]:
    """Gộp tổng hợp CafeF + Vietstock theo cùng cấu trúc thư mục output/YYYY/TICKER."""
    combined: Dict[str, Dict[str, object]] = {}
    for db_path in db_paths:
        if not Path(db_path).exists():
            continue
        for row in summarize_reports_by_ticker(Path(db_path), output_dir):
            ticker = str(row.get("ticker", "UNKNOWN") or "UNKNOWN").upper()
            target = combined.setdefault(ticker, {
                "ticker": ticker, "total": 0, "downloaded": 0, "exists": 0,
                "skipped_cache": 0, "no_download_link": 0, "error": 0, "latest_date": "",
            })
            for key in ("total", "downloaded", "exists", "skipped_cache", "no_download_link", "error"):
                target[key] = int(target.get(key, 0) or 0) + int(row.get(key, 0) or 0)
            latest = str(row.get("latest_date", "") or "")
            if latest and latest > str(target.get("latest_date", "") or ""):
                target["latest_date"] = latest
    return sorted(combined.values(), key=lambda x: (-int(x.get("exists", 0)), -int(x.get("total", 0)), str(x.get("ticker", ""))))


def export_combined_metadata(out_dir: Path) -> Tuple[Path, Optional[Path]]:
    """Xuất metadata gộp từ 2 SQLite: CafeF + Vietstock."""
    db_sources = [
        ("cafef", out_dir / "cafef_reports_2026.sqlite"),
        ("vietstock", out_dir / "vietstock_reports_2026.sqlite"),
    ]
    cols = ["website", "ticker", "report_date", "title", "source", "status", "local_file", "report_url", "download_url", "summary", "error"]
    rows: List[Tuple[object, ...]] = []
    for website, db_path in db_sources:
        if not db_path.exists():
            continue
        try:
            with sqlite3.connect(db_path) as con:
                for r in con.execute(
                    "SELECT ticker, report_date, title, source, status, local_file, report_url, download_url, summary, error "
                    "FROM reports ORDER BY report_date DESC, ticker, title"
                ).fetchall():
                    rows.append((website, *r))
        except Exception:
            continue

    csv_path = out_dir / "all_sources_reports_2026_metadata.csv"
    xlsx_path = out_dir / "all_sources_reports_2026_metadata.xlsx"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(cols)
        writer.writerows(rows)

    try:
        import pandas as pd
        df = pd.DataFrame(rows, columns=cols)
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="reports_all_sources")
            summary_rows = summarize_reports_by_ticker_multi([db for _src, db in db_sources], out_dir)
            pd.DataFrame(summary_rows).to_excel(writer, index=False, sheet_name="summary_by_ticker")
            if not df.empty:
                pivot = df.groupby(["website", "ticker", "status"], dropna=False).size().reset_index(name="count")
                pivot.to_excel(writer, index=False, sheet_name="pivot_by_status")
        return csv_path, xlsx_path
    except Exception:
        return csv_path, None


def _is_report_file_path(path: Path) -> bool:
    """Kiểm tra file tải bằng trình duyệt có phải báo cáo hợp lệ không."""
    if not path.exists() or path.name.endswith((".crdownload", ".part", ".tmp")):
        return False
    if path.suffix.lower() in ASSET_EXTS:
        return False
    ok, _reason = validate_downloaded_file(path, None)
    return ok


def _extract_report_urls_from_performance_logs(driver, base_url: str = "") -> List[str]:
    """Đọc Chrome performance log để bắt URL PDF thật phát sinh sau khi click nút Tải về."""
    urls: List[str] = []
    try:
        import json
        logs = driver.get_log("performance")
    except Exception:
        return urls
    for entry in logs:
        try:
            msg = json.loads(entry.get("message", "{}"))
            params = msg.get("message", {}).get("params", {})
            for key in ("request", "response"):
                obj = params.get(key, {}) or {}
                raw = obj.get("url") or ""
                for u in extract_report_file_urls_from_text(raw, base_url):
                    if u not in urls:
                        urls.append(u)
        except Exception:
            continue
    return urls


def selenium_click_download(report_url: str, download_dir: Path, timeout: int = 60) -> Tuple[str, str]:
    """
    Fallback mạnh cho CafeF khi nút Tải về dùng JavaScript.

    Bản sửa lỗi INVALID_DOWNLOAD:
    - Không nhận file asset/icon như Vector.png.
    - Bật Chrome performance log để bắt URL PDF thật từ network sau khi click.
    - Nếu bắt được URL cafefnew.mediacdn.vn/.../PhanTichBaoCao/*.pdf thì tải lại bằng requests
      và validate magic bytes, thay vì lưu nhầm file .bin/.png.
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
    except Exception as exc:
        return "", f"Chưa cài Selenium: {exc}"

    ensure_dir(download_dir)
    before = {x.name for x in download_dir.iterdir() if x.is_file()}

    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1366,900")
    opts.add_argument(f"--user-agent={USER_AGENT}")
    opts.set_capability("goog:loggingPrefs", {"performance": "ALL"})
    opts.add_experimental_option("prefs", {
        "download.default_directory": str(download_dir.resolve()),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True,
        "safebrowsing.enabled": True,
    })

    def newest_valid_file() -> Optional[Path]:
        files = [x for x in download_dir.iterdir() if x.is_file() and x.name not in before]
        complete = [x for x in files if not x.name.endswith((".crdownload", ".part", ".tmp"))]
        complete.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        for f in complete:
            if _is_report_file_path(f):
                return f
            # Xóa asset/icon tải nhầm để không bị coi là thành công.
            if f.suffix.lower() in ASSET_EXTS or f.stat().st_size < 4096:
                try:
                    f.unlink()
                except Exception:
                    pass
        return None

    driver = None
    errors: List[str] = []
    try:
        driver = webdriver.Chrome(options=opts)
        driver.get(report_url)

        # Ưu tiên element có text Tải về. Lấy nhiều candidate để nếu click nhầm icon thì thử tiếp.
        xpaths = [
            "//a[contains(normalize-space(.), 'Tải về')]",
            "//button[contains(normalize-space(.), 'Tải về')]",
            "//*[self::div or self::span or self::p][contains(normalize-space(.), 'Tải về')]",
            "//*[contains(translate(@class,'DOWNLOAD','download'), 'download')]",
            "//*[contains(translate(@onclick,'DOWNLOAD','download'), 'download')]",
        ]
        elements = []
        seen_ids = set()
        for xp in xpaths:
            try:
                for el in driver.find_elements(By.XPATH, xp):
                    if not el.is_displayed():
                        continue
                    eid = el.id
                    if eid not in seen_ids:
                        elements.append(el)
                        seen_ids.add(eid)
            except Exception as exc:
                errors.append(str(exc)[:120])

        if not elements:
            try:
                elements = [WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.XPATH, "//*[contains(normalize-space(.), 'Tải về')]")))]
            except Exception as exc:
                return "", f"Selenium không thấy nút Tải về: {exc}"

        network_urls: List[str] = []
        for el in elements[:8]:
            try:
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                time.sleep(0.3)
                try:
                    el.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", el)

                end = time.time() + timeout
                while time.time() < end:
                    f = newest_valid_file()
                    if f:
                        return str(f), ""

                    # Nếu click mở tab/window PDF hoặc gọi network tới file thật, bắt URL và tải lại.
                    try:
                        for h in driver.window_handles:
                            driver.switch_to.window(h)
                            for u in extract_report_file_urls_from_text(driver.current_url, report_url):
                                if u not in network_urls:
                                    network_urls.append(u)
                    except Exception:
                        pass
                    for u in _extract_report_urls_from_performance_logs(driver, report_url):
                        if u not in network_urls:
                            network_urls.append(u)
                    if network_urls:
                        sess = make_session(insecure_ssl=True)
                        for u in network_urls:
                            try:
                                tmp_dest = download_dir / ("selenium_network_download_" + hashlib.md5(u.encode('utf-8')).hexdigest()[:8])
                                saved = download_file(sess, u, tmp_dest, referer=report_url)
                                if _is_report_file_path(saved):
                                    return str(saved), ""
                            except Exception as exc:
                                errors.append(f"network url lỗi {u}: {str(exc)[:180]}")
                    time.sleep(0.7)
            except Exception as exc:
                errors.append(str(exc)[:180])
                continue

        msg = "Selenium đã click nhưng không bắt được file PDF hợp lệ."
        if errors:
            msg += " Chi tiết gần nhất: " + " | ".join(errors[-3:])
        return "", msg
    except Exception as exc:
        return "", f"Selenium fallback lỗi: {exc}"
    finally:
        try:
            if driver:
                driver.quit()
        except Exception:
            pass


def enrich_item_from_detail(session: requests.Session, item: ReportItem) -> ReportItem:
    """Lấy thêm Mã CK / nguồn / ngày từ trang detail nếu listing thiếu."""
    try:
        if is_vietstock_url(item.report_url):
            if not item.download_url:
                doc_id = extract_vietstock_doc_id(item.report_url)
                if doc_id:
                    item.download_url = urljoin(item.report_url, f"/downloadedoc/{doc_id}")
            item.ticker = extract_ticker(item.title, item.summary, COMMON_VN_TICKERS)
            return item
        r = http_get(session, item.report_url)
        soup = BeautifulSoup(r.text, "lxml")
        text = normalize_text(soup.get_text(" "))
        m = re.search(r"Mã CK\s*:\s*([A-Z]{2,5})\b", text, re.I)
        if m and m.group(1).upper() not in BLACKLIST_TICKERS:
            item.ticker = m.group(1).upper()
        m = re.search(r"Nguồn báo cáo\s*:\s*(.+?)\s+Loại báo cáo\s*:", text, re.I)
        if m and not item.source:
            item.source = normalize_text(m.group(1))
        m = re.search(r"Ngày phát hành\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", text, re.I)
        if m:
            d = parse_vn_date(m.group(1))
            if d:
                item.date_text = d.strftime("%d/%m/%Y")
                item.report_date = d.isoformat()
    except Exception:
        pass
    return item



class CafeFCrawler:
    def __init__(
        self,
        base_url: str,
        output_dir: Path,
        start_date: date,
        end_date: date,
        max_pages: int,
        delay: float,
        use_selenium_fallback: bool,
        insecure_ssl: bool,
        use_cache: bool,
        log_func,
        item_func,
        stop_event: threading.Event,
    ):
        self.base_url = base_url
        self.output_dir = ensure_dir(output_dir)
        self.start_date = start_date
        self.end_date = end_date
        self.max_pages = max_pages
        self.delay = delay
        self.use_selenium_fallback = use_selenium_fallback
        self.insecure_ssl = insecure_ssl
        self.use_cache = use_cache
        self.log = log_func
        self.on_item = item_func
        self.stop_event = stop_event
        self.session = make_session(insecure_ssl=insecure_ssl)
        self.ticker_universe = load_ticker_universe(output_dir)
        self.source_name = "vietstock" if is_vietstock_url(base_url) else "cafef"
        self.db_path = self.output_dir / f"{self.source_name}_reports_2026.sqlite"
        init_db(self.db_path)
        self.seen_report_keys: set = set()
        # Selenium driver dùng riêng cho việc bấm phân trang listing CafeF.
        # Giữ driver xuyên suốt vòng crawl để có thể tự click Next/Page button
        # thay vì chỉ đổi URL thủ công (?p=2, /trang-2.chn...).
        self.listing_driver = None
        self.listing_current_page = 0

    def page_candidates(self, page: int) -> List[str]:
        if page <= 1:
            return [self.base_url]
        if is_vietstock_url(self.base_url):
            return [
                build_page_url(self.base_url, page, "page"),
                build_page_url(self.base_url, page, "p"),
                self.base_url,
            ]
        return [
            build_page_url(self.base_url, page, "p"),
            build_page_url(self.base_url, page, "page"),
            build_page_url(self.base_url, page, "trang"),
        ]

    def _init_listing_driver(self):
        """Khởi tạo Chrome Selenium để bấm trực tiếp phân trang listing."""
        if self.listing_driver is not None:
            return self.listing_driver
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
        except Exception as exc:
            raise RuntimeError(
                "Chưa cài Selenium/ChromeDriver để tự click phân trang. "
                "Cài bằng: python -m pip install -U selenium webdriver-manager"
            ) from exc

        opts = Options()
        opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--window-size=1366,900")
        opts.add_argument(f"--user-agent={USER_AGENT}")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(60)
        self.listing_driver = driver
        self.listing_current_page = 0
        return driver

    def _safe_click(self, driver, element) -> None:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
            time.sleep(0.25)
            element.click()
        except Exception:
            driver.execute_script("arguments[0].click();", element)

    def _wait_listing_ready(self, driver, timeout: int = 20) -> None:
        """Đợi listing có report link hoặc pagination render xong."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait

        WebDriverWait(driver, timeout).until(
            lambda d: (
                len(d.find_elements(
                    By.XPATH,
                    "//a[contains(@href, '/du-lieu/report/') or contains(@href, '/bao-cao-phan-tich/')]"
                )) > 0
                or len(d.find_elements(By.CSS_SELECTOR, "#report-paging li.next a")) > 0
                or "downloadedoc" in d.page_source
                or "report-paging" in d.page_source
                or "pagination-footer" in d.page_source
            )
        )


    def _click_vietstock_next_or_page(self, driver, next_page: int) -> bool:
        """Click đúng nút Next của Vietstock ở cuối trang listing.

        HTML thực tế:
        <ul class="pagination pull-right no-wrapper" id="report-paging">
            <li class="next" id="page-next ">
                <a href="javascript:void(0)" page="2" aria-label="next">
                    <i class="fa fa-angle-right"></i>
                </a>
            </li>
        </ul>
        """
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(0.5)

        selectors = [
            "#report-paging li.next a[aria-label='next']",
            "#report-paging li.next a[page]",
            "ul#report-paging li.next a",
            "li.next a[aria-label='next']",
        ]

        next_el = None
        for css in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, css)
                elements = [e for e in elements if e.is_displayed() and e.is_enabled()]
                if elements:
                    next_el = elements[-1]
                    break
            except Exception:
                continue

        if next_el is None:
            self.log(f"Không tìm thấy nút Next Vietstock để sang trang {next_page}.")
            return False

        # Nếu <li> cha bị disabled thì đã tới trang cuối.
        try:
            parent_li = next_el.find_element(By.XPATH, "./parent::*")
            parent_class = (parent_li.get_attribute("class") or "").lower()
            if "disabled" in parent_class:
                self.log("Nút Next Vietstock đã bị disabled — có thể đã tới trang cuối.")
                return False
        except Exception:
            pass

        # Vietstock gắn số trang kế tiếp vào attribute page.
        try:
            page_attr = next_el.get_attribute("page")
            if page_attr:
                page_num = int(str(page_attr).strip())
                if page_num < next_page:
                    self.log(f"Nút Next đang trỏ tới page={page_num}, nhỏ hơn trang cần tới {next_page}. Dừng.")
                    return False
        except Exception:
            pass

        before_html = driver.page_source
        before_url = driver.current_url

        try:
            self._safe_click(driver, next_el)
        except Exception:
            try:
                driver.execute_script("arguments[0].click();", next_el)
            except Exception as exc:
                self.log(f"Click nút Next Vietstock lỗi: {exc}")
                return False

        try:
            WebDriverWait(driver, 20).until(
                lambda d: d.page_source != before_html or d.current_url != before_url
            )
        except Exception:
            # Một số lần Vietstock render AJAX chậm hoặc page_source thay đổi không rõ rệt.
            time.sleep(1.5)

        time.sleep(max(0.6, min(self.delay, 1.5)))
        return True

    def _click_listing_page(self, target_page: int) -> Tuple[str, str]:
        """Mở/click tới target_page trên listing CafeF và trả về page_source."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait

        driver = self._init_listing_driver()
        if self.listing_current_page <= 0:
            self.log("Selenium listing pagination: mở trang 1 và sẽ tự click Next/Page button.")
            driver.get(self.base_url)
            self._wait_listing_ready(driver)
            self.listing_current_page = 1

        if target_page < self.listing_current_page:
            driver.get(self.base_url)
            self._wait_listing_ready(driver)
            self.listing_current_page = 1

        while self.listing_current_page < target_page:
            next_page = self.listing_current_page + 1
            before = driver.page_source
            clicked = False

            if is_vietstock_url(self.base_url):
                # Vietstock: tự động cuộn xuống cuối trang và click nút Next/ô mũi tên khoanh đỏ.
                clicked = self._click_vietstock_next_or_page(driver, next_page)

            if not clicked:
                page_button_xpaths = [
                    f"//*[contains(@class,'pagination-footer')]//button[contains(@class,'page-btn') and normalize-space(.)='{next_page}']",
                    f"//button[contains(@class,'page-btn') and normalize-space(.)='{next_page}']",
                ]
                for xp in page_button_xpaths:
                    buttons = driver.find_elements(By.XPATH, xp)
                    buttons = [b for b in buttons if b.is_displayed() and b.is_enabled()]
                    if buttons:
                        self._safe_click(driver, buttons[0])
                        clicked = True
                        break

            if not clicked:
                next_xpaths = [
                    "(//*[contains(@class,'pagination-footer')]//button[contains(@class,'btn-nav') and contains(@class,'enable')])[last()]",
                    "(//button[contains(@class,'btn-nav') and contains(@class,'enable')])[last()]",
                    "(//*[contains(@class,'pagination-footer')]//button[.//img[contains(@src,'buttonNext')]])[last()]",
                ]
                for xp in next_xpaths:
                    buttons = driver.find_elements(By.XPATH, xp)
                    buttons = [b for b in buttons if b.is_displayed() and b.is_enabled()]
                    if buttons:
                        self._safe_click(driver, buttons[-1])
                        clicked = True
                        break

            if not clicked:
                raise RuntimeError(f"Không tìm thấy nút phân trang để đi từ trang {self.listing_current_page} sang {next_page}.")

            WebDriverWait(driver, 20).until(
                lambda d: d.page_source != before or bool(d.find_elements(
                    By.XPATH,
                    f"//button[contains(@class,'page-btn') and contains(@class,'active') and normalize-space(.)='{next_page}']"
                ))
            )
            time.sleep(max(0.4, min(self.delay, 1.2)))
            self._wait_listing_ready(driver)
            self.listing_current_page = next_page
            self.log(f"Đã click sang trang {self.listing_current_page} bằng nút điều hướng.")

        return driver.page_source, driver.current_url

    def _fetch_listing_by_url(self, page: int) -> Tuple[str, str]:
        errors = []
        for url in self.page_candidates(page):
            try:
                r = http_get(self.session, url)
                html = r.text
                # Có report link thì coi là OK.
                if "/du-lieu/report/" in html or "/bao-cao-phan-tich/" in html or "downloadedoc" in html or page == 1:
                    return html, r.url
            except Exception as exc:
                errors.append(f"{url}: {exc}")
        raise RuntimeError("Không tải được trang listing: " + " | ".join(errors[:3]))

    def fetch_listing(self, page: int) -> Tuple[str, str]:
        # Khi bật Selenium fallback, ưu tiên bấm phân trang thật trên UI CafeF.
        # Nếu Selenium/Chrome lỗi, tự rơi về phương án đổi URL cũ để app vẫn chạy được.
        if self.use_selenium_fallback:
            try:
                return self._click_listing_page(page)
            except Exception as exc:
                self.log(f"Selenium click phân trang lỗi ở trang {page}: {exc}. Thử fallback bằng URL tĩnh.")
        return self._fetch_listing_by_url(page)

    def close_listing_driver(self) -> None:
        try:
            if self.listing_driver is not None:
                self.listing_driver.quit()
        except Exception:
            pass
        finally:
            self.listing_driver = None
            self.listing_current_page = 0

    def in_range(self, item: ReportItem) -> bool:
        d = parse_vn_date(item.date_text or item.report_date)
        if not d:
            return True  # Không loại nếu không parse được ngày; giữ để user kiểm tra.
        return self.start_date <= d <= self.end_date

    def older_than_start(self, items: List[ReportItem]) -> bool:
        dates = [parse_vn_date(i.date_text or i.report_date) for i in items]
        dates = [d for d in dates if d]
        return bool(dates) and max(dates) < self.start_date

    def process_item(self, item: ReportItem) -> ReportItem:
        try:
            d = parse_vn_date(item.date_text or item.report_date)
            if d:
                item.report_date = date_to_iso(d)
                item.date_text = d.strftime("%d/%m/%Y")

            item.ticker = extract_ticker(item.title, item.summary, self.ticker_universe)

            # Cache cấp report_url: nếu báo cáo đã từng xử lý trong SQLite, bỏ qua ngay.
            # Đặt trước enrich/detail để không tốn request mở trang detail cho báo cáo cũ.
            if self.use_cache:
                cached = cached_report_item(self.db_path, item.report_url)
                if cached:
                    item.title = cached.title or item.title
                    item.ticker = cached.ticker or item.ticker
                    item.report_date = cached.report_date or item.report_date
                    item.date_text = cached.date_text or item.date_text
                    item.source = cached.source or item.source
                    item.summary = cached.summary or item.summary
                    item.download_url = cached.download_url
                    item.local_file = cached.local_file
                    item.status = "SKIPPED_CACHED"
                    item.error = f"Đã có trong cache SQLite với trạng thái cũ: {cached.status}"
                    return item

            item = enrich_item_from_detail(self.session, item)

            year = item.report_date[:4] if item.report_date else "UNKNOWN_YEAR"
            ticker_dir = ensure_dir(self.output_dir / year / item.ticker)
            hash6 = hashlib.md5(item.report_url.encode("utf-8")).hexdigest()[:6]
            date_prefix = item.report_date or "no-date"
            filename = f"{date_prefix}_{item.ticker}_{safe_filename(item.title)}_{hash6}"
            dest = ticker_dir / filename

            # Nếu đã tồn tại file cùng stem và file hợp lệ, bỏ qua tải lại.
            # Nếu file cũ là .bin/icon/HTML lỗi thì xoá để tải lại PDF thật.
            existing = list(ticker_dir.glob(filename + ".*"))
            existing = [p for p in existing if not p.name.endswith((".part", ".tmp", ".crdownload"))]
            valid_existing = []
            for p in existing:
                ok, _reason = validate_downloaded_file(p, None)
                if ok:
                    valid_existing.append(p)
                else:
                    try:
                        p.unlink()
                    except Exception:
                        pass
            if valid_existing:
                item.local_file = str(valid_existing[0])
                item.status = "EXISTS"
                upsert_db(self.db_path, item)
                return item

            # Ưu tiên link lấy trực tiếp từ nút "Tải về" trên listing CafeF.
            # Nếu link này không hợp lệ, mới fallback sang parse trang detail.
            dl_urls: List[str] = []
            msg = ""
            if item.download_url:
                cleaned_dl = _clean_candidate_url(item.download_url, item.report_url)
                if cleaned_dl:
                    dl_urls.append(cleaned_dl)
                    self.log(f"Link Tải về từ listing: {item.ticker} | {cleaned_dl}")
                else:
                    self.log(f"Bỏ qua link tải không phải báo cáo: {item.ticker} | {item.download_url}")
            detail_urls, detail_msg = find_download_urls_from_detail(self.session, item.report_url)
            for u in detail_urls:
                if u not in dl_urls:
                    dl_urls.append(u)
            msg = detail_msg

            last_download_error = ""
            if dl_urls:
                for dl_url in dl_urls:
                    try:
                        item.download_url = dl_url
                        saved = download_file(self.session, dl_url, dest, referer=item.report_url)
                        item.local_file = str(saved)
                        item.status = "DOWNLOADED"
                        last_download_error = ""
                        break
                    except Exception as exc:
                        last_download_error = str(exc)
                        continue
                if item.status != "DOWNLOADED" and not self.use_selenium_fallback:
                    item.status = "INVALID_DOWNLOAD"
                    item.error = "Các link tải tĩnh đều không tạo được file hợp lệ. " + last_download_error
            if item.status != "DOWNLOADED" and self.use_selenium_fallback:
                selenium_dir = ensure_dir(ticker_dir / "_selenium_tmp")
                saved_path, selenium_msg = selenium_click_download(item.report_url, selenium_dir)
                if saved_path:
                    src = Path(saved_path)
                    final = ticker_dir / (filename + src.suffix.lower())
                    if final.exists():
                        final = ticker_dir / (filename + "_" + hashlib.md5(str(time.time()).encode()).hexdigest()[:4] + src.suffix.lower())
                    src.rename(final)
                    item.local_file = str(final)
                    item.download_url = "(downloaded_by_selenium_click)"
                    item.status = "DOWNLOADED_SELENIUM"
                    try:
                        selenium_dir.rmdir()
                    except Exception:
                        pass
                else:
                    item.status = "NO_DOWNLOAD_LINK" if not last_download_error else "INVALID_DOWNLOAD"
                    item.error = (msg + " | " if msg else "") + (last_download_error + " | " if last_download_error else "") + selenium_msg
            if not dl_urls and not self.use_selenium_fallback:
                item.status = "NO_DOWNLOAD_LINK"
                item.error = msg

            upsert_db(self.db_path, item)
            return item
        except Exception as exc:
            item.status = "ERROR"
            item.error = f"{exc}\n{traceback.format_exc(limit=2)}"
            upsert_db(self.db_path, item)
            return item

    def run(self) -> None:
        self.log(f"Bắt đầu crawl [{self.source_name.upper()}]: {self.base_url}")
        self.log(f"Khoảng ngày: {self.start_date.isoformat()} → {self.end_date.isoformat()}")
        if self.insecure_ssl:
            self.log("SSL fallback đang bật: nếu verify CA lỗi, script sẽ thử lại với verify=False.")
        total_seen = 0
        total_kept = 0
        total_skipped_cache = 0
        if self.use_cache:
            self.log(f"Cache SQLite đang bật: đã có {count_cached_reports(self.db_path)} report trong cache. App sẽ chỉ tải báo cáo mới.")

        for page in range(1, self.max_pages + 1):
            if self.stop_event.is_set():
                self.log("Đã dừng theo yêu cầu.")
                break
            try:
                html, final_url = self.fetch_listing(page)
                items = parse_listing_page(html, final_url, self.ticker_universe)
                self.log(f"Trang {page}: tìm thấy {len(items)} báo cáo | {final_url}")
            except Exception as exc:
                self.log(f"Lỗi trang {page}: {exc}")
                break

            if not items:
                self.log("Không còn item hoặc cấu trúc trang đã thay đổi.")
                break

            page_keys = {normalize_report_url(i.report_url) for i in items if i.report_url}
            if page > 1 and page_keys and page_keys.issubset(self.seen_report_keys):
                self.log("Trang này lặp lại toàn bộ báo cáo đã xử lý trước đó; dừng để tránh đếm trùng/tải trùng.")
                break

            total_seen += len(items)
            filtered = [i for i in items if self.in_range(i)]
            unique_filtered = []
            for i in filtered:
                k = normalize_report_url(i.report_url)
                if k and k in self.seen_report_keys:
                    continue
                if k:
                    self.seen_report_keys.add(k)
                unique_filtered.append(i)
            filtered = unique_filtered
            total_kept += len(filtered)

            for item in filtered:
                if self.stop_event.is_set():
                    break
                item = self.process_item(item)
                if item.status == "SKIPPED_CACHED":
                    total_skipped_cache += 1
                self.on_item(item)
                self.log(f"[{item.status}] {item.ticker} | {item.date_text} | {item.title}")
                time.sleep(max(self.delay, 0))

            # Nếu trang đang sorted mới nhất và toàn bộ ngày đã cũ hơn start_date thì dừng sớm.
            if self.older_than_start(items):
                self.log("Các báo cáo trên trang đã cũ hơn ngày bắt đầu; dừng crawl.")
                break

        self.close_listing_driver()
        csv_path, xlsx_path = export_metadata(self.db_path, self.output_dir)
        self.log(f"Hoàn tất. Seen={total_seen}, kept={total_kept}, skipped_cache={total_skipped_cache}")
        self.log(f"Metadata CSV: {csv_path}")
        if xlsx_path:
            self.log(f"Metadata Excel: {xlsx_path}")
        else:
            self.log("Không xuất được Excel vì thiếu pandas/openpyxl; CSV vẫn đã được tạo.")


class App(tk.Tk):
    """Tkinter UI nâng cấp: dashboard + theo dõi riêng CafeF/Vietstock + tab tổng thể."""

    def __init__(self):
        super().__init__()
        self.title("Report Downloader 2026 | CafeF + Vietstock Dashboard")
        self.geometry("1460x860")
        self.minsize(1220, 720)

        self.stop_event = threading.Event()
        self.worker: Optional[threading.Thread] = None
        self.ui_queue: "queue.Queue[Tuple[str, object]]" = queue.Queue()
        self.rows: List[ReportItem] = []
        self.overview_records: List[Dict[str, object]] = []

        self._init_style()
        self._build_ui()
        self.after(150, self._poll_queue)

    # ----------------------------- UI STYLE -----------------------------
    def _init_style(self):
        try:
            style = ttk.Style(self)
            if "clam" in style.theme_names():
                style.theme_use("clam")
            style.configure("TFrame", background="#f5f7fb")
            style.configure("Card.TFrame", background="#ffffff", relief="flat")
            style.configure("TLabel", background="#f5f7fb", font=("Segoe UI", 10))
            style.configure("CardTitle.TLabel", background="#ffffff", foreground="#64748b", font=("Segoe UI", 9, "bold"))
            style.configure("CardValue.TLabel", background="#ffffff", foreground="#0f172a", font=("Segoe UI", 18, "bold"))
            style.configure("Header.TLabel", background="#f5f7fb", foreground="#0f172a", font=("Segoe UI", 16, "bold"))
            style.configure("Subtle.TLabel", background="#f5f7fb", foreground="#64748b", font=("Segoe UI", 9))
            style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=(10, 6))
            style.configure("Treeview", rowheight=28, font=("Segoe UI", 9))
            style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
            style.configure("TLabelframe", background="#f5f7fb")
            style.configure("TLabelframe.Label", background="#f5f7fb", foreground="#334155", font=("Segoe UI", 10, "bold"))
        except Exception:
            pass

    def _build_ui(self):
        self.url_var = tk.StringVar(value=BASE_URL)
        self.out_var = tk.StringVar(value=str(Path.cwd() / "BaoCao_PhanTich_2026"))
        self.start_var = tk.StringVar(value=DEFAULT_START)
        self.end_var = tk.StringVar(value=DEFAULT_END)
        self.pages_var = tk.StringVar(value="200")
        self.delay_var = tk.StringVar(value="0.8")
        self.selenium_var = tk.BooleanVar(value=True)
        self.insecure_ssl_var = tk.BooleanVar(value=DEFAULT_SSL_INSECURE)
        self.use_cache_var = tk.BooleanVar(value=True)
        self.both_sources_var = tk.BooleanVar(value=True)
        self.auto_stop_cache_var = tk.BooleanVar(value=True)
        self.cache_stop_limit_var = tk.StringVar(value=str(DEFAULT_CACHE_STOP_LIMIT))
        self.cache_stop_triggered = False
        self.filter_var = tk.StringVar(value="")
        self.overview_filter_var = tk.StringVar(value="")
        self.overview_ticker_var = tk.StringVar(value="")
        self.overview_min_upside_var = tk.StringVar(value="")
        self.overview_thesis_var = tk.StringVar(value="")
        self.overview_driver_var = tk.StringVar(value="")

        self.stat_vars = {
            "cafef_files": tk.StringVar(value="0"),
            "vietstock_files": tk.StringVar(value="0"),
            "total_files": tk.StringVar(value="0"),
            "errors": tk.StringVar(value="0"),
            "running": tk.StringVar(value="Sẵn sàng"),
        }

        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root)
        header.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(header, text="Report Downloader Dashboard", style="Header.TLabel").pack(side=tk.LEFT)
        ttk.Label(header, text="Theo dõi riêng CafeF/Vietstock, file tải, cache, lỗi và bức tranh tổng thể", style="Subtle.TLabel").pack(side=tk.LEFT, padx=(14, 0))

        self._build_config(root)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        self.dashboard_tab = ttk.Frame(self.notebook, padding=10)
        self.files_tab = ttk.Frame(self.notebook, padding=10)
        self.overview_tab = ttk.Frame(self.notebook, padding=10)
        self.log_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.dashboard_tab, text="Dashboard")
        self.notebook.add(self.files_tab, text="File tải phiên này")
        self.notebook.add(self.overview_tab, text="Tổng thể tất cả file")
        self.notebook.add(self.log_tab, text="Log kỹ thuật")

        self._build_dashboard_tab()
        self._build_files_tab()
        self._build_overview_tab()
        self._build_log_tab()

        self.status_var = tk.StringVar(value="Sẵn sàng")
        ttk.Label(root, textvariable=self.status_var, relief=tk.SUNKEN, anchor="w").pack(fill=tk.X, pady=(8, 0))

    def _build_config(self, parent):
        cfg = ttk.LabelFrame(parent, text="Cấu hình tải báo cáo", padding=10)
        cfg.pack(fill=tk.X)

        ttk.Label(cfg, text="Link nguồn").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.url_var, width=96).grid(row=0, column=1, columnspan=5, sticky="ew", padx=4, pady=4)
        ttk.Button(cfg, text="CafeF", command=lambda: self.url_var.set(BASE_URL)).grid(row=0, column=6, padx=4, pady=4)
        ttk.Button(cfg, text="Vietstock", command=lambda: self.url_var.set(VIETSTOCK_BASE_URL)).grid(row=0, column=7, padx=4, pady=4)

        ttk.Label(cfg, text="Thư mục lưu").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.out_var, width=80).grid(row=1, column=1, columnspan=4, sticky="ew", padx=4, pady=4)
        ttk.Button(cfg, text="Chọn...", command=self.choose_output).grid(row=1, column=5, padx=4, pady=4)
        ttk.Button(cfg, text="Mở thư mục", command=self.open_output).grid(row=1, column=6, padx=4, pady=4)
        ttk.Button(cfg, text="Refresh tổng thể", command=self.refresh_overview_from_db).grid(row=1, column=7, padx=4, pady=4)

        ttk.Label(cfg, text="Từ ngày").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.start_var, width=14).grid(row=2, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(cfg, text="Đến ngày").grid(row=2, column=2, sticky="e", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.end_var, width=14).grid(row=2, column=3, sticky="w", padx=4, pady=4)
        ttk.Label(cfg, text="Max pages").grid(row=2, column=4, sticky="e", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.pages_var, width=10).grid(row=2, column=5, sticky="w", padx=4, pady=4)
        ttk.Label(cfg, text="Delay").grid(row=2, column=6, sticky="e", padx=4, pady=4)
        ttk.Entry(cfg, textvariable=self.delay_var, width=8).grid(row=2, column=7, sticky="w", padx=4, pady=4)

        self.start_btn = ttk.Button(cfg, text="▶ START tải báo cáo", style="Accent.TButton", command=self.start_download)
        self.start_btn.grid(row=3, column=0, padx=4, pady=8, sticky="w")
        self.stop_btn = ttk.Button(cfg, text="■ STOP", command=self.stop_download, state=tk.DISABLED)
        self.stop_btn.grid(row=3, column=1, padx=4, pady=8, sticky="w")
        ttk.Button(cfg, text="Xuất lại CSV/Excel", command=self.export_again).grid(row=3, column=2, padx=4, pady=8, sticky="w")
        ttk.Button(cfg, text="Xóa cache SQLite", command=self.clear_cache).grid(row=3, column=3, padx=4, pady=8, sticky="w")

        ttk.Checkbutton(cfg, text="Chạy đồng thời CafeF + Vietstock, lưu chung thư mục theo mã", variable=self.both_sources_var).grid(row=4, column=0, columnspan=4, padx=4, pady=4, sticky="w")
        ttk.Checkbutton(cfg, text="Chỉ tải báo cáo mới, bỏ qua cache SQLite", variable=self.use_cache_var).grid(row=4, column=4, columnspan=2, padx=4, pady=4, sticky="w")
        ttk.Checkbutton(cfg, text="Tự dừng khi Cache mỗi nguồn đạt", variable=self.auto_stop_cache_var).grid(row=4, column=6, padx=4, pady=4, sticky="e")
        ttk.Entry(cfg, textvariable=self.cache_stop_limit_var, width=6).grid(row=4, column=7, padx=4, pady=4, sticky="w")
        ttk.Checkbutton(cfg, text="Selenium tự click phân trang + fallback tải JS/PDF", variable=self.selenium_var).grid(row=5, column=0, columnspan=4, padx=4, pady=4, sticky="w")
        ttk.Checkbutton(cfg, text="Bỏ qua SSL certificate nếu proxy/CA lỗi", variable=self.insecure_ssl_var).grid(row=5, column=4, columnspan=3, padx=4, pady=4, sticky="w")

        cfg.columnconfigure(1, weight=1)
        cfg.columnconfigure(4, weight=1)

    def _make_card(self, parent, title, var, subtitle=""):
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6)
        ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(card, textvariable=var, style="CardValue.TLabel").pack(anchor="w", pady=(4, 0))
        if subtitle:
            ttk.Label(card, text=subtitle, style="CardTitle.TLabel").pack(anchor="w", pady=(2, 0))
        return card

    def _build_dashboard_tab(self):
        cards = ttk.Frame(self.dashboard_tab)
        cards.pack(fill=tk.X, pady=(0, 12))
        self._make_card(cards, "CafeF - file hợp lệ", self.stat_vars["cafef_files"], "Đếm từ SQLite + file local")
        self._make_card(cards, "Vietstock - file hợp lệ", self.stat_vars["vietstock_files"], "Đếm từ SQLite + file local")
        self._make_card(cards, "Tổng file hợp lệ", self.stat_vars["total_files"], "Toàn bộ thư mục output")
        self._make_card(cards, "Lỗi/không tải được", self.stat_vars["errors"], "NO_LINK / INVALID / ERROR")
        self._make_card(cards, "Trạng thái", self.stat_vars["running"], "Tiến độ hiện tại")

        panes = ttk.PanedWindow(self.dashboard_tab, orient=tk.HORIZONTAL)
        panes.pack(fill=tk.BOTH, expand=True)

        src_frame = ttk.LabelFrame(panes, text="Thống kê theo nguồn", padding=8)
        panes.add(src_frame, weight=1)
        src_cols = ("website", "valid", "downloaded", "cached", "no_link", "error", "total")
        self.source_tree = ttk.Treeview(src_frame, columns=src_cols, show="headings", height=8)
        src_headers = {"website":"Nguồn", "valid":"File hợp lệ", "downloaded":"Tải mới", "cached":"Cache", "no_link":"Không link", "error":"Lỗi", "total":"Tổng record"}
        for c in src_cols:
            self.source_tree.heading(c, text=src_headers[c])
            self.source_tree.column(c, width=105, anchor="center")
        self.source_tree.pack(fill=tk.BOTH, expand=True)

        ticker_frame = ttk.LabelFrame(panes, text="Top mã có nhiều file nhất", padding=8)
        panes.add(ticker_frame, weight=2)
        summary_cols = ("ticker", "total", "downloaded", "exists", "cached", "no_link", "error", "latest")
        self.summary_tree = ttk.Treeview(ticker_frame, columns=summary_cols, show="headings", height=8)
        summary_headings = {
            "ticker": "Mã", "total": "Tổng", "downloaded": "Tải mới", "exists": "File hợp lệ",
            "cached": "Cache", "no_link": "Không link", "error": "Lỗi", "latest": "Ngày mới nhất",
        }
        summary_widths = {"ticker": 70, "total": 70, "downloaded": 80, "exists": 95, "cached": 80, "no_link": 90, "error": 70, "latest": 110}
        for c in summary_cols:
            self.summary_tree.heading(c, text=summary_headings[c])
            self.summary_tree.column(c, width=summary_widths[c], anchor="center")
        self.summary_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sc = ttk.Scrollbar(ticker_frame, orient=tk.VERTICAL, command=self.summary_tree.yview)
        sc.pack(side=tk.RIGHT, fill=tk.Y)
        self.summary_tree.configure(yscrollcommand=sc.set)

    def _build_files_tab(self):
        top = ttk.Frame(self.files_tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Lọc mã / tiêu đề / nguồn / trạng thái:").pack(side=tk.LEFT)
        e = ttk.Entry(top, textvariable=self.filter_var, width=38)
        e.pack(side=tk.LEFT, padx=6)
        e.bind("<KeyRelease>", lambda _e: self.refresh_table())
        ttk.Button(top, text="Clear", command=lambda: (self.filter_var.set(""), self.refresh_table())).pack(side=tk.LEFT)
        ttk.Button(top, text="Mở link tải/report", command=self.open_selected_download_url).pack(side=tk.RIGHT)

        cols = ("website", "time", "ticker", "date", "title", "broker", "status", "file")
        self.tree = ttk.Treeview(self.files_tab, columns=cols, show="headings", height=20)
        headings = {
            "website": "Tải ở", "time": "Thời gian", "ticker": "Mã", "date": "Ngày BC", "title": "Tiêu đề",
            "broker": "Nguồn BC", "status": "Trạng thái", "file": "File local",
        }
        widths = {"website": 90, "time": 150, "ticker": 70, "date": 95, "title": 430, "broker": 120, "status": 140, "file": 440}
        for c in cols:
            self.tree.heading(c, text=headings[c], command=lambda col=c: self.sort_by(col))
            self.tree.column(c, width=widths[c], anchor="w")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(self.files_tab, orient=tk.VERTICAL, command=self.tree.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>", self.open_selected_file)

    def _build_overview_tab(self):
        header = ttk.Frame(self.overview_tab)
        header.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(
            header,
            text="Bức tranh đầu tư tổng thể: lọc theo mã, giá mục tiêu, upside, thesis và drivers",
            style="CardTitle.TLabel",
        ).pack(side=tk.LEFT)
        ttk.Button(header, text="Refresh từ DB", command=self.refresh_overview_from_db).pack(side=tk.RIGHT)

        filters = ttk.LabelFrame(self.overview_tab, text="Bộ lọc investment view", padding=8)
        filters.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(filters, text="Mã").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ticker_entry = ttk.Entry(filters, textvariable=self.overview_ticker_var, width=10)
        ticker_entry.grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(filters, text="Upside tối thiểu %").grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(filters, textvariable=self.overview_min_upside_var, width=10).grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(filters, text="Thesis chứa").grid(row=0, column=4, sticky="w", padx=4, pady=3)
        ttk.Entry(filters, textvariable=self.overview_thesis_var, width=24).grid(row=0, column=5, sticky="ew", padx=4, pady=3)
        ttk.Label(filters, text="Drivers chứa").grid(row=0, column=6, sticky="w", padx=4, pady=3)
        ttk.Entry(filters, textvariable=self.overview_driver_var, width=24).grid(row=0, column=7, sticky="ew", padx=4, pady=3)
        ttk.Label(filters, text="Tìm nhanh").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        quick_entry = ttk.Entry(filters, textvariable=self.overview_filter_var, width=60)
        quick_entry.grid(row=1, column=1, columnspan=5, sticky="ew", padx=4, pady=3)
        ttk.Button(filters, text="Lọc", command=self.render_overview_table).grid(row=1, column=6, padx=4, pady=3, sticky="ew")
        ttk.Button(
            filters,
            text="Clear",
            command=lambda: (
                self.overview_filter_var.set(""),
                self.overview_ticker_var.set(""),
                self.overview_min_upside_var.set(""),
                self.overview_thesis_var.set(""),
                self.overview_driver_var.set(""),
                self.render_overview_table(),
            ),
        ).grid(row=1, column=7, padx=4, pady=3, sticky="ew")
        filters.columnconfigure(5, weight=1)
        filters.columnconfigure(7, weight=1)

        for entry in (ticker_entry, quick_entry):
            entry.bind("<KeyRelease>", lambda _e: self.render_overview_table())

        cols = ("ticker", "website", "date", "target_price", "upside", "thesis", "drivers", "broker", "status", "valid", "file")
        self.overview_tree = ttk.Treeview(self.overview_tab, columns=cols, show="headings", height=24)
        headers = {
            "ticker":"Mã", "website":"Nguồn tải", "date":"Ngày BC", "target_price":"Giá mục tiêu",
            "upside":"Upside", "thesis":"Thesis / khuyến nghị", "drivers":"Drivers chính",
            "broker":"Nguồn BC", "status":"Trạng thái", "valid":"File OK", "file":"File local"
        }
        widths = {
            "ticker":70, "website":90, "date":95, "target_price":120, "upside":85,
            "thesis":330, "drivers":360, "broker":120, "status":120, "valid":70, "file":360
        }
        for c in cols:
            self.overview_tree.heading(c, text=headers[c])
            anchor = "center" if c in {"ticker", "website", "date", "target_price", "upside", "status", "valid"} else "w"
            self.overview_tree.column(c, width=widths[c], anchor=anchor)
        self.overview_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(self.overview_tab, orient=tk.VERTICAL, command=self.overview_tree.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.overview_tree.configure(yscrollcommand=scroll.set)
        self.overview_tree.bind("<Double-1>", self.open_overview_record)

    def _build_log_tab(self):
        self.log_text = tk.Text(self.log_tab, height=16, wrap=tk.WORD, bg="#0f172a", fg="#e2e8f0", insertbackground="#e2e8f0", font=("Consolas", 10))
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll = ttk.Scrollbar(self.log_tab, orient=tk.VERTICAL, command=self.log_text.yview)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=log_scroll.set)

    # ----------------------------- DATA HELPERS -----------------------------
    def source_label_from_url(self, url: str) -> str:
        return "Vietstock" if is_vietstock_url(url or "") else "CafeF"

    def choose_output(self):
        p = filedialog.askdirectory(title="Chọn thư mục lưu báo cáo")
        if p:
            self.out_var.set(p)
            self.refresh_overview_from_db()

    def open_output(self):
        p = Path(self.out_var.get()).expanduser()
        ensure_dir(p)
        webbrowser.open(p.as_uri())

    def _selected_db_paths(self) -> List[Path]:
        out_dir = Path(self.out_var.get()).expanduser()
        if self.both_sources_var.get():
            return [out_dir / "cafef_reports_2026.sqlite", out_dir / "vietstock_reports_2026.sqlite"]
        return [out_dir / ("vietstock_reports_2026.sqlite" if is_vietstock_url(self.url_var.get()) else "cafef_reports_2026.sqlite")]

    def parse_input_date(self, s: str) -> date:
        d = parse_vn_date(s)
        if not d:
            raise ValueError(f"Ngày không hợp lệ: {s}. Dùng dd/mm/yyyy")
        return d


    def _format_number_text(self, value: str) -> str:
        """Chuẩn hóa số đọc từ text báo cáo: giữ dạng người dùng dễ nhìn."""
        v = normalize_text(value)
        if not v:
            return ""
        return v.replace(",", ".")

    def _extract_investment_fields(self, title: str, summary: str, local_file: str = "") -> Dict[str, object]:
        """Rút nhanh giá mục tiêu / upside / thesis / drivers từ metadata.

        Lưu ý: crawler hiện lưu title + summary từ listing; nếu báo cáo không công bố
        giá mục tiêu/upside trong listing, ô sẽ để trống để tránh bịa số liệu.
        """
        text = normalize_text(" ".join([title or "", summary or "", Path(local_file).stem if local_file else ""]))
        text_l = text.lower()

        target_price = ""
        target_patterns = [
            r"(?:giá\s*mục\s*tiêu|target\s*price|tp|fair\s*value|giá\s*hợp\s*lý)\s*(?:[:：=]|là|ở\s*mức|đạt)?\s*([0-9][0-9\.,]{1,8})\s*(?:đồng|vnd|nghìn|k|/cp)?",
            r"([0-9][0-9\.,]{1,8})\s*(?:đồng|vnd|nghìn|k)?\s*/?\s*cp\s*(?:,\s*)?(?:tương\s*ứng|imply|upside)",
        ]
        for pat in target_patterns:
            m = re.search(pat, text, flags=re.I)
            if m:
                target_price = self._format_number_text(m.group(1))
                break

        upside = ""
        upside_value: Optional[float] = None
        upside_patterns = [
            r"(?:upside|tiềm\s*năng\s*tăng\s*giá|dư\s*địa\s*tăng|tăng\s*giá)\s*(?:[:：=]|khoảng|là|đạt)?\s*([+-]?\d+(?:[\.,]\d+)?)\s*%",
            r"([+-]?\d+(?:[\.,]\d+)?)\s*%\s*(?:upside|tiềm\s*năng\s*tăng|dư\s*địa\s*tăng)",
        ]
        for pat in upside_patterns:
            m = re.search(pat, text, flags=re.I)
            if m:
                raw = m.group(1).replace(",", ".")
                try:
                    upside_value = float(raw)
                    upside = f"{upside_value:.1f}%"
                except Exception:
                    upside = raw + "%"
                break

        # Thesis: ưu tiên khuyến nghị + target/upside; nếu không có thì dùng tiêu đề đã rút gọn.
        rating = ""
        rating_patterns = [
            r"\b(khuyến\s*nghị\s*(?:mua|khả\s*quan|trung\s*lập|nắm\s*giữ|bán)|mua|khả\s*quan|trung\s*lập|nắm\s*giữ|bán)\b",
            r"\b(buy|outperform|add|hold|neutral|sell|underperform)\b",
        ]
        for pat in rating_patterns:
            m = re.search(pat, text_l, flags=re.I)
            if m:
                rating = normalize_text(m.group(1)).title()
                break

        thesis_parts = []
        if rating:
            thesis_parts.append(rating)
        if target_price:
            thesis_parts.append(f"GMT {target_price}")
        if upside:
            thesis_parts.append(f"Upside {upside}")
        title_clean = normalize_text(title)
        if title_clean:
            thesis_parts.append(title_clean)
        thesis = " | ".join(thesis_parts)
        if len(thesis) > 260:
            thesis = thesis[:257].rstrip() + "..."

        # Drivers: cố gắng lấy phần sau các từ khóa; fallback là summary ngắn.
        drivers = ""
        driver_patterns = [
            r"(?:động\s*lực|drivers?|catalysts?|luận\s*điểm|triển\s*vọng|hỗ\s*trợ)\s*(?:chính)?\s*(?:[:：-]|gồm|đến\s*từ)?\s*(.{20,380})",
            r"(?:nhờ|được\s*hỗ\s*trợ\s*bởi|supported\s*by|driven\s*by|underpinned\s*by)\s*(.{20,320})",
        ]
        for pat in driver_patterns:
            m = re.search(pat, text, flags=re.I)
            if m:
                drivers = normalize_text(m.group(1))
                break
        if not drivers:
            drivers = normalize_text(summary or "")
        # Cắt ở các đoạn noise thường gặp.
        drivers = re.split(r"\s+(?:Tải về|Download|Nguồn\s*:|Source\s*:|Ngày phát hành|Loại báo cáo)\b", drivers, maxsplit=1, flags=re.I)[0]
        if len(drivers) > 320:
            drivers = drivers[:317].rstrip() + "..."

        return {
            "target_price": target_price,
            "upside": upside,
            "upside_value": upside_value,
            "thesis": thesis,
            "drivers": drivers,
        }

    def _safe_float_filter(self, value: str) -> Optional[float]:
        value = normalize_text(value).replace("%", "").replace(",", ".")
        if not value:
            return None
        try:
            return float(value)
        except Exception:
            return None

    def _load_records_from_db(self) -> List[Dict[str, object]]:
        out_dir = Path(self.out_var.get()).expanduser()
        db_sources = [("CafeF", out_dir / "cafef_reports_2026.sqlite"), ("Vietstock", out_dir / "vietstock_reports_2026.sqlite")]
        records: List[Dict[str, object]] = []
        for website, db_path in db_sources:
            if not db_path.exists():
                continue
            try:
                with sqlite3.connect(db_path) as con:
                    rows = con.execute(
                        """
                        SELECT ticker, report_date, date_text, title, source, status, local_file, report_url,
                               download_url, summary, error, updated_at
                        FROM reports
                        ORDER BY updated_at DESC, report_date DESC, ticker, title
                        """
                    ).fetchall()
                for r in rows:
                    local_file = r[6] or ""
                    valid = False
                    if local_file and Path(local_file).exists():
                        valid, _reason = validate_downloaded_file(Path(local_file), None)
                    invest = self._extract_investment_fields(r[3] or "", r[9] or "", local_file)
                    records.append({
                        "website": website, "ticker": r[0] or "UNKNOWN", "report_date": r[1] or "",
                        "date_text": r[2] or "", "title": r[3] or "", "broker": r[4] or "",
                        "status": r[5] or "", "local_file": local_file, "report_url": r[7] or "",
                        "download_url": r[8] or "", "summary": r[9] or "", "error": r[10] or "",
                        "updated_at": r[11] or "", "valid_file": valid,
                        "target_price": invest.get("target_price", ""),
                        "upside": invest.get("upside", ""),
                        "upside_value": invest.get("upside_value", None),
                        "thesis": invest.get("thesis", ""),
                        "drivers": invest.get("drivers", ""),
                    })
            except Exception as exc:
                self.append_log(f"Không đọc được DB {db_path}: {exc}")
        return records

    def _stats_from_records(self, records: List[Dict[str, object]]) -> Dict[str, Dict[str, int]]:
        stats: Dict[str, Dict[str, int]] = {
            "CafeF": {"valid": 0, "downloaded": 0, "cached": 0, "no_link": 0, "error": 0, "total": 0},
            "Vietstock": {"valid": 0, "downloaded": 0, "cached": 0, "no_link": 0, "error": 0, "total": 0},
        }
        seen_valid_files = {"CafeF": set(), "Vietstock": set()}
        for rec in records:
            website = str(rec.get("website") or "CafeF")
            if website not in stats:
                stats[website] = {"valid": 0, "downloaded": 0, "cached": 0, "no_link": 0, "error": 0, "total": 0}
                seen_valid_files[website] = set()
            stats[website]["total"] += 1
            status = str(rec.get("status") or "").upper()
            if status in ("DOWNLOADED", "DOWNLOADED_SELENIUM", "EXISTS"):
                stats[website]["downloaded"] += 1
            if status == "SKIPPED_CACHED":
                stats[website]["cached"] += 1
            if status in ("NO_DOWNLOAD_LINK", "INVALID_DOWNLOAD"):
                stats[website]["no_link"] += 1
            if status == "ERROR":
                stats[website]["error"] += 1
            lf = str(rec.get("local_file") or "")
            if rec.get("valid_file") and lf:
                seen_valid_files[website].add(str(Path(lf).resolve()))
        for website, files in seen_valid_files.items():
            stats.setdefault(website, {"valid": 0, "downloaded": 0, "cached": 0, "no_link": 0, "error": 0, "total": 0})["valid"] = len(files)
        return stats

    def _update_stat_cards(self, records: Optional[List[Dict[str, object]]] = None):
        if records is None:
            records = self._load_records_from_db()
        stats = self._stats_from_records(records)
        cafef = stats.get("CafeF", {})
        vietstock = stats.get("Vietstock", {})
        cafef_valid = int(cafef.get("valid", 0) or 0)
        vietstock_valid = int(vietstock.get("valid", 0) or 0)
        errors = sum(int(v.get("error", 0) or 0) + int(v.get("no_link", 0) or 0) for v in stats.values())
        self.stat_vars["cafef_files"].set(str(cafef_valid))
        self.stat_vars["vietstock_files"].set(str(vietstock_valid))
        self.stat_vars["total_files"].set(str(cafef_valid + vietstock_valid))
        self.stat_vars["errors"].set(str(errors))

        try:
            self.source_tree.delete(*self.source_tree.get_children())
            for website in ("CafeF", "Vietstock"):
                row = stats.get(website, {"valid":0,"downloaded":0,"cached":0,"no_link":0,"error":0,"total":0})
                self.source_tree.insert("", tk.END, values=(website, row["valid"], row["downloaded"], row["cached"], row["no_link"], row["error"], row["total"]))
        except Exception:
            pass

    # ----------------------------- ACTIONS -----------------------------
    def clear_cache(self):
        db_paths = self._selected_db_paths()
        existing = [p for p in db_paths if p.exists()]
        if not existing:
            messagebox.showinfo("Cache SQLite", "Chưa có cache SQLite để xóa.")
            return
        if not messagebox.askyesno("Xóa cache SQLite", "Xóa cache sẽ khiến lần chạy sau có thể tải lại các báo cáo cũ. Bạn chắc chắn muốn xóa?"):
            return
        backups = []
        try:
            for db_path in existing:
                backup = db_path.with_suffix(".sqlite.bak")
                if backup.exists():
                    backup.unlink()
                db_path.rename(backup)
                backups.append(str(backup))
            self.refresh_overview_from_db()
            messagebox.showinfo("Cache SQLite", "Đã xóa cache hiện tại. File cũ được backup tại:\n" + "\n".join(backups))
        except Exception as exc:
            messagebox.showerror("Lỗi xóa cache", str(exc))

    def start_download(self):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Đang chạy", "Crawler đang chạy.")
            return
        try:
            start_d = self.parse_input_date(self.start_var.get())
            end_d = self.parse_input_date(self.end_var.get())
            if start_d > end_d:
                raise ValueError("Từ ngày phải <= Đến ngày")
            max_pages = int(self.pages_var.get())
            delay = float(self.delay_var.get())
            cache_stop_limit = int(self.cache_stop_limit_var.get())
            if cache_stop_limit <= 0:
                raise ValueError("Ngưỡng tự dừng cache phải > 0")
            out_dir = Path(self.out_var.get()).expanduser()
            ensure_dir(out_dir)
        except Exception as exc:
            messagebox.showerror("Lỗi cấu hình", str(exc))
            return

        self.stop_event.clear()
        self.cache_stop_triggered = False
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self.rows.clear()
        self.refresh_table()
        self.log_text.delete("1.0", tk.END)
        self.status_var.set("Đang crawl CafeF + Vietstock..." if self.both_sources_var.get() else "Đang crawl...")
        self.stat_vars["running"].set("Đang chạy")
        self.notebook.select(self.dashboard_tab)

        source_urls = [BASE_URL, VIETSTOCK_BASE_URL] if self.both_sources_var.get() else [self.url_var.get().strip()]
        crawlers = []
        for src_url in source_urls:
            crawlers.append(CafeFCrawler(
                base_url=src_url,
                output_dir=out_dir,
                start_date=start_d,
                end_date=end_d,
                max_pages=max_pages,
                delay=delay,
                use_selenium_fallback=self.selenium_var.get(),
                insecure_ssl=self.insecure_ssl_var.get(),
                use_cache=self.use_cache_var.get(),
                log_func=lambda msg: self.ui_queue.put(("log", msg)),
                item_func=lambda item: self.ui_queue.put(("item", item)),
                stop_event=self.stop_event,
            ))

        self.worker = threading.Thread(target=self._run_multi_workers, args=(crawlers, out_dir), daemon=True)
        self.worker.start()

    def _run_multi_workers(self, crawlers: List[CafeFCrawler], out_dir: Path):
        errors: List[str] = []

        def run_one(crawler: CafeFCrawler):
            try:
                crawler.run()
            except Exception as exc:
                errors.append(f"{crawler.source_name}: {exc}")
                self.ui_queue.put(("log", f"FATAL [{crawler.source_name.upper()}]: {exc}\n{traceback.format_exc()}"))
            finally:
                try:
                    crawler.close_listing_driver()
                except Exception:
                    pass

        threads = [threading.Thread(target=run_one, args=(c,), daemon=True) for c in crawlers]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        if len(crawlers) >= 2:
            try:
                csv_path, xlsx_path = export_combined_metadata(out_dir)
                self.ui_queue.put(("log", f"Metadata gộp CafeF + Vietstock CSV: {csv_path}"))
                if xlsx_path:
                    self.ui_queue.put(("log", f"Metadata gộp CafeF + Vietstock Excel: {xlsx_path}"))
            except Exception as exc:
                self.ui_queue.put(("log", f"Không xuất được metadata gộp: {exc}"))

        done_status = "Tự dừng do đạt quota cache" if self.cache_stop_triggered and not errors else ("Hoàn tất" if not errors else "Có lỗi")
        self.ui_queue.put(("done", done_status))

    def stop_download(self):
        self.stop_event.set()
        self.status_var.set("Đang dừng...")
        self.stat_vars["running"].set("Đang dừng")

    # ----------------------------- AUTO STOP -----------------------------
    def _source_cache_counts_live(self) -> Dict[str, int]:
        """Đếm số dòng SKIPPED_CACHED trong phiên hiện tại theo từng nguồn."""
        counts = {"CafeF": 0, "Vietstock": 0}
        seen = set()
        for item in self.rows:
            key = normalize_report_url(item.report_url) or item.local_file or f"{item.ticker}|{item.title}|{item.date_text}"
            if key in seen:
                continue
            seen.add(key)
            if (item.status or "").upper() == "SKIPPED_CACHED":
                website = self.source_label_from_url(item.report_url)
                counts[website] = counts.get(website, 0) + 1
        return counts

    def _maybe_auto_stop_by_cache_quota(self) -> None:
        """Tự dừng khi cache của nguồn đạt ngưỡng cấu hình.

        - Nếu chạy đồng thời CafeF + Vietstock: dừng khi cả hai nguồn đều đạt ngưỡng.
        - Nếu chạy một nguồn: dừng khi nguồn đang chọn đạt ngưỡng.
        """
        if self.cache_stop_triggered or not self.auto_stop_cache_var.get():
            return
        try:
            limit = int(self.cache_stop_limit_var.get())
        except Exception:
            limit = DEFAULT_CACHE_STOP_LIMIT
        if limit <= 0:
            return

        counts = self._source_cache_counts_live()
        cafef_cache = counts.get("CafeF", 0)
        vietstock_cache = counts.get("Vietstock", 0)

        if self.both_sources_var.get():
            should_stop = cafef_cache >= limit and vietstock_cache >= limit
            reason = f"CafeF cache={cafef_cache}/{limit}, Vietstock cache={vietstock_cache}/{limit}"
        else:
            active_source = self.source_label_from_url(self.url_var.get().strip())
            active_cache = counts.get(active_source, 0)
            should_stop = active_cache >= limit
            reason = f"{active_source} cache={active_cache}/{limit}"

        if should_stop:
            self.cache_stop_triggered = True
            self.stop_event.set()
            self.status_var.set("Tự dừng do đạt quota cache")
            self.stat_vars["running"].set("Tự dừng: cache quota")
            self.append_log(f"AUTO STOP: Cache đã đạt ngưỡng tự dừng ({reason}). App sẽ dừng sau khi các tác vụ hiện tại kết thúc.")

    # ----------------------------- RENDERING -----------------------------
    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == "log":
                    self.append_log(str(payload))
                elif kind == "item":
                    item = payload  # type: ignore[assignment]
                    try:
                        setattr(item, "ui_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    except Exception:
                        pass
                    self.rows.append(item)  # type: ignore[arg-type]
                    self.refresh_table()
                    self.refresh_summary_live()
                    self._maybe_auto_stop_by_cache_quota()
                elif kind == "done":
                    self.start_btn.configure(state=tk.NORMAL)
                    self.stop_btn.configure(state=tk.DISABLED)
                    self.status_var.set(str(payload))
                    self.stat_vars["running"].set(str(payload))
                    self.refresh_summary_from_db()
                    self.refresh_overview_from_db()
        except queue.Empty:
            pass
        self.after(150, self._poll_queue)

    def append_log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{ts}] {msg}\n")
        self.log_text.see(tk.END)

    def refresh_table(self):
        q = self.filter_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        for i, item in enumerate(self.rows):
            website = self.source_label_from_url(item.report_url)
            ui_time = getattr(item, "ui_time", "") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            haystack = " ".join([website, item.ticker, item.title, item.source, item.status, item.download_url, item.local_file]).lower()
            if q and q not in haystack:
                continue
            self.tree.insert("", tk.END, iid=str(i), values=(
                website,
                ui_time,
                item.ticker,
                item.date_text or item.report_date,
                item.title,
                item.source,
                item.status,
                item.local_file,
            ))

    def _summary_rows_from_items(self, items: List[ReportItem]) -> List[Dict[str, object]]:
        summary: Dict[str, Dict[str, object]] = {}
        seen_keys = set()
        valid_files_by_ticker: Dict[str, set] = {}
        for item in items:
            key = normalize_report_url(item.report_url) or item.local_file or f"{item.ticker}|{item.title}|{item.date_text}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            ticker = (item.ticker or "UNKNOWN").upper()
            row = summary.setdefault(ticker, {"ticker": ticker, "total": 0, "downloaded": 0, "exists": 0, "skipped_cache": 0, "no_download_link": 0, "error": 0, "latest_date": ""})
            row["total"] = int(row["total"]) + 1
            status = (item.status or "").upper()
            if status in ("DOWNLOADED", "DOWNLOADED_SELENIUM", "EXISTS"):
                row["downloaded"] = int(row["downloaded"]) + 1
            elif status == "SKIPPED_CACHED":
                row["skipped_cache"] = int(row["skipped_cache"]) + 1
            elif status in ("NO_DOWNLOAD_LINK", "INVALID_DOWNLOAD"):
                row["no_download_link"] = int(row["no_download_link"]) + 1
            elif status == "ERROR":
                row["error"] = int(row["error"]) + 1
            if item.local_file:
                lp = Path(item.local_file)
                if lp.exists():
                    ok, _reason = validate_downloaded_file(lp, None)
                    if ok:
                        valid_files_by_ticker.setdefault(ticker, set()).add(str(lp.resolve()))
            d = item.report_date or item.date_text or ""
            if d and str(d) > str(row["latest_date"]):
                row["latest_date"] = d
        for ticker, files in valid_files_by_ticker.items():
            if ticker in summary:
                summary[ticker]["exists"] = len(files)
        return sorted(summary.values(), key=lambda x: (-int(x.get("exists", 0)), -int(x.get("total", 0)), str(x.get("ticker", ""))))

    def _render_summary(self, rows: List[Dict[str, object]]):
        try:
            self.summary_tree.delete(*self.summary_tree.get_children())
        except Exception:
            return
        for row in rows:
            self.summary_tree.insert("", tk.END, values=(row.get("ticker", "UNKNOWN"), row.get("total", 0), row.get("downloaded", 0), row.get("exists", 0), row.get("skipped_cache", 0), row.get("no_download_link", 0), row.get("error", 0), row.get("latest_date", "")))

    def refresh_summary_live(self):
        self._render_summary(self._summary_rows_from_items(self.rows))
        records = []
        for item in self.rows:
            website = self.source_label_from_url(item.report_url)
            valid = False
            if item.local_file and Path(item.local_file).exists():
                valid, _reason = validate_downloaded_file(Path(item.local_file), None)
            records.append({"website": website, "status": item.status, "local_file": item.local_file, "valid_file": valid})
        self._update_stat_cards(records)

    def refresh_summary_from_db(self):
        out_dir = Path(self.out_var.get()).expanduser()
        db_paths = self._selected_db_paths()
        rows = summarize_reports_by_ticker_multi(db_paths, out_dir) if len(db_paths) > 1 else summarize_reports_by_ticker(db_paths[0], out_dir)
        if rows:
            self._render_summary(rows)
        else:
            self.refresh_summary_live()

    def refresh_overview_from_db(self):
        self.overview_records = self._load_records_from_db()
        self.render_overview_table()
        self._update_stat_cards(self.overview_records)
        self.refresh_summary_from_db()

    def render_overview_table(self):
        q = self.overview_filter_var.get().strip().lower()
        ticker_q = self.overview_ticker_var.get().strip().upper()
        thesis_q = self.overview_thesis_var.get().strip().lower()
        driver_q = self.overview_driver_var.get().strip().lower()
        min_upside = self._safe_float_filter(self.overview_min_upside_var.get())

        self.overview_tree.delete(*self.overview_tree.get_children())
        for i, rec in enumerate(self.overview_records):
            ticker = str(rec.get("ticker", "UNKNOWN") or "UNKNOWN").upper()
            thesis = str(rec.get("thesis", "") or "")
            drivers = str(rec.get("drivers", "") or "")

            haystack = " ".join(str(rec.get(k, "")) for k in (
                "website", "ticker", "title", "broker", "status", "local_file",
                "report_url", "download_url", "summary", "target_price", "upside",
                "thesis", "drivers"
            )).lower()

            if ticker_q and ticker_q not in ticker:
                continue
            if q and q not in haystack:
                continue
            if thesis_q and thesis_q not in thesis.lower():
                continue
            if driver_q and driver_q not in drivers.lower():
                continue
            if min_upside is not None:
                upside_value = rec.get("upside_value")
                if upside_value is None:
                    continue
                try:
                    if float(upside_value) < min_upside:
                        continue
                except Exception:
                    continue

            self.overview_tree.insert("", tk.END, iid=str(i), values=(
                ticker,
                rec.get("website", ""),
                rec.get("date_text", "") or rec.get("report_date", ""),
                rec.get("target_price", ""),
                rec.get("upside", ""),
                thesis,
                drivers,
                rec.get("broker", ""),
                rec.get("status", ""),
                "OK" if rec.get("valid_file") else "",
                rec.get("local_file", ""),
            ))

    def sort_by(self, col: str):
        idx_map = {"website":"report_url", "time":"ui_time", "ticker":"ticker", "date":"report_date", "title":"title", "broker":"source", "status":"status", "file":"local_file"}
        attr = idx_map.get(col, "ticker")
        self.rows.sort(key=lambda x: getattr(x, attr, "") or "")
        self.refresh_table()

    # ----------------------------- OPEN / EXPORT -----------------------------
    def open_selected_download_url(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Link tải", "Chọn một dòng báo cáo trước.")
            return
        item = self.rows[int(sel[0])]
        if item.download_url and item.download_url.startswith("http"):
            webbrowser.open(item.download_url)
        elif item.report_url:
            webbrowser.open(item.report_url)
        else:
            messagebox.showwarning("Link tải", "Dòng này chưa có link tải hoặc link report.")

    def open_selected_file(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.rows[int(sel[0])]
        if item.local_file and Path(item.local_file).exists():
            p = Path(item.local_file)
            ok, reason = validate_downloaded_file(p, None)
            if ok:
                webbrowser.open(p.as_uri())
            else:
                messagebox.showerror("File tải về không hợp lệ", f"Không mở được file:\n{p}\n\nLý do: {reason}\n\nGợi ý: xóa file lỗi/cache rồi chạy lại, hoặc bật Selenium fallback.")
        elif item.download_url and item.download_url.startswith("http"):
            webbrowser.open(item.download_url)
        elif item.report_url:
            webbrowser.open(item.report_url)

    def open_overview_record(self, _event=None):
        sel = self.overview_tree.selection()
        if not sel:
            return
        rec = self.overview_records[int(sel[0])]
        local_file = str(rec.get("local_file") or "")
        if local_file and Path(local_file).exists():
            webbrowser.open(Path(local_file).as_uri())
        elif rec.get("download_url"):
            webbrowser.open(str(rec.get("download_url")))
        elif rec.get("report_url"):
            webbrowser.open(str(rec.get("report_url")))

    def export_again(self):
        out_dir = Path(self.out_var.get()).expanduser()
        db_paths = self._selected_db_paths()
        if not any(p.exists() for p in db_paths):
            messagebox.showwarning("Chưa có dữ liệu", "Chưa thấy database SQLite để xuất.")
            return
        if len(db_paths) > 1:
            csv_path, xlsx_path = export_combined_metadata(out_dir)
            msg = f"Đã xuất metadata gộp CafeF + Vietstock CSV:\n{csv_path}"
            if xlsx_path:
                msg += f"\n\nĐã xuất Excel gộp:\n{xlsx_path}"
        else:
            csv_path, xlsx_path = export_metadata(db_paths[0], out_dir)
            msg = f"Đã xuất CSV:\n{csv_path}"
            if xlsx_path:
                msg += f"\n\nĐã xuất Excel:\n{xlsx_path}"
        self.refresh_overview_from_db()
        messagebox.showinfo("Xuất metadata", msg)
def main():
    # Theme mặc định ổn định trên Windows/macOS.
    app = App()
    try:
        style = ttk.Style(app)
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass
    app.mainloop()


if __name__ == "__main__":
    main()
