"""Lớp discovery bundle: nạp ID/URL báo cáo do agent/trình duyệt phát hiện.

Tham khảo môi trường cào báo cáo trong repo BAO-CAO-DOANH-NGHIEP_LONG
(shared/moi-truong-cao-bao-cao, kiểm chứng thật 29/12/2026):
- Vietstock: GET /downloadedoc/{id} trả PDF công khai (HEAD 404, luôn GET);
  endpoint tìm kiếm trả rỗng nên ID phải phát hiện từ href giao diện.
- CafeF: HTML trang report có thể chứa URL PDF mediacdn (PhanTichBaoCao);
  trích được thì tải, không thì ghi metadata/tóm tắt công khai, không đoán URL.
- Vietcap: PDF proxy bằng script trả HTML vỏ ứng dụng -> ghi chưa lấy được,
  cần trình duyệt/phiên hợp lệ, không lách.
- Manifest ghi mức truy cập trung thực: full_text / public_summary /
  seen_not_retrieved / locked; khử trùng cross-source bằng sha256;
  ngày gốc khác ngày đăng lại; PDF quét gắn cờ scanned (<300 ký tự/trang).
Nguyên tắc: giãn request >=1,5s/host, dừng host khi 401/403/429, không vòng
qua đăng nhập/paywall, User-Agent minh bạch.
"""
from __future__ import annotations

import hashlib
import html as html_mod
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

import requests

USER_AGENT = "VN-Equity-Report-Intelligence/2.1 (public reports; polite crawl)"
KINDS = {"company_analysis", "sector_analysis", "financial_statement",
         "annual_report", "other"}
ACCESS_LABELS = {"full_text": "toàn văn", "public_summary": "tóm tắt công khai",
                 "seen_not_retrieved": "thấy nhưng chưa lấy được", "locked": "khóa"}
_last_request: Dict[str, float] = {}


class Blocked(Exception):
    pass


def _fetch(url: str, timeout: int = 30, delay: float = 1.5) -> bytes:
    host = urlparse(url).netloc
    wait = delay - (time.time() - _last_request.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    try:
        resp = requests.get(url, timeout=timeout,
                            headers={"User-Agent": USER_AGENT})
        if resp.status_code in (401, 403, 429):
            raise Blocked(f"{host} trả {resp.status_code}; dừng nguồn, không lách")
        resp.raise_for_status()
        return resp.content
    finally:
        _last_request[host] = time.time()


def vietstock_id(value) -> str:
    m = re.search(r"(?:downloadedoc|bao-cao-phan-tich)/(\d+)", str(value))
    if m:
        return m.group(1)
    if str(value).isdigit():
        return str(value)
    raise ValueError(f"Không rút được ID Vietstock từ {value!r}")


def cafef_pdf_urls(raw: bytes) -> List[str]:
    """URL PDF thật trong HTML CafeF, ưu tiên mediacdn PhanTichBaoCao."""
    s = html_mod.unescape(raw.decode("utf-8", "ignore"))
    urls, seen = [], set()
    for u in re.findall(r'https?://[^\s"\'<>]+?\.pdf(?:\?[^\s"\'<>]*)?', s, re.I):
        u = u.rstrip(").,;")
        if u not in seen:
            seen.add(u)
            urls.append(u)
    urls.sort(key=lambda u: (0 if "mediacdn" in u and "PhanTichBaoCao" in u
                             else 1 if "mediacdn" in u else 2))
    return urls


def _slug(text, fallback="bao-cao") -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", str(text or "")).strip("-")[:80] or fallback


def _pdf_stats(path: Path) -> Dict:
    data = path.read_bytes()
    stats = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
             "pages": None, "text_chars": None, "scanned": None}
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        stats["pages"] = len(reader.pages)
        chars = sum(len(p.extract_text() or "") for p in reader.pages)
        stats["text_chars"] = chars
        stats["scanned"] = bool(stats["pages"]) and chars / stats["pages"] < 300
    except Exception:
        pass
    return stats


def _set_access(entry: Dict, level: str, note: Optional[str] = None) -> None:
    entry["access_level"] = level
    entry["access_label"] = ACCESS_LABELS[level]
    if note:
        entry["note"] = note


def _save_pdf(entry: Dict, body: bytes, out_dir: Path, name: str) -> bool:
    if not body.startswith(b"%PDF"):
        _set_access(entry, "seen_not_retrieved",
                    f"Không trả PDF ({len(body)} byte); cần trình duyệt/phiên hợp lệ, không lách.")
        return False
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    path.write_bytes(body)
    entry["path"] = str(path)
    entry.update(_pdf_stats(path))
    _set_access(entry, "full_text",
                "PDF quét: cần đọc hình/OCR." if entry.get("scanned") else entry.get("note"))
    return True


def normalize_item(raw: Dict, subject_type: str, subject_value: str) -> Dict:
    kind = raw.get("kind") or ("sector_analysis" if subject_type == "sector"
                               else "company_analysis")
    if kind not in KINDS:
        raise ValueError(f"kind không hợp lệ: {kind!r} (chọn trong {sorted(KINDS)})")
    return {
        "source": raw.get("source"), "kind": kind,
        "ticker": raw.get("ticker") or (subject_value if subject_type == "ticker" else None),
        "sector": raw.get("sector") or (subject_value if subject_type == "sector" else None),
        "broker": raw.get("broker"),
        "date": raw.get("date"),  # ngày gốc, không phải ngày đăng lại
        "title": raw.get("title"), "url": raw.get("url"),
        "id": str(raw["id"]) if raw.get("id") is not None else None,
        "pdf_url": raw.get("pdf_url"), "name": raw.get("name"),
        "local_path": raw.get("local_path"),
        "reused": False,
        "path": None, "pages": None, "text_chars": None, "scanned": None,
        "sha256": None, "bytes": None, "duplicate_of": None,
        "access_level": "seen_not_retrieved",
        "access_label": ACCESS_LABELS["seen_not_retrieved"],
        "note": raw.get("note"),
    }


def _is_valid_pdf(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0 \
            and path.read_bytes()[:5] == b"%PDF-"
    except OSError:
        return False


def _reuse_existing(entry: Dict, path: Path) -> Dict:
    """Dùng lại PDF đã có trong kho, không tải mới (chốt 30/12/2026)."""
    entry["path"] = str(path)
    entry["reused"] = True
    entry.update(_pdf_stats(path))
    _set_access(entry, "full_text",
                "PDF quét: cần đọc hình/OCR." if entry.get("scanned")
                else "Sử dụng lại file đã có trong kho, không tải mới.")
    return entry


def _find_existing(entry: Dict, out_dir: Path,
                   manifest_entries: Optional[List[Dict]] = None
                   ) -> Optional[Path]:
    """Tìm file đã có cho mục này: manifest cũ trước, rồi tên file xác định."""
    for old in manifest_entries or []:
        same_id = entry.get("id") and str(old.get("id") or "") == str(entry["id"])
        same_pdf = entry.get("pdf_url") and old.get("pdf_url") == entry["pdf_url"]
        same_url = entry.get("url") and old.get("url") == entry["url"]
        if same_id or same_pdf or same_url:
            old_path = Path(str(old.get("path") or ""))
            if _is_valid_pdf(old_path):
                return old_path
            # Manifest ghi đường dẫn tuyệt đối của máy cũ: thử tên file
            # trong thư mục đích hiện tại.
            candidate = out_dir / old_path.name
            if old_path.name and _is_valid_pdf(candidate):
                return candidate
    names = []
    if entry.get("name"):
        names.append(str(entry["name"]))
    rid = None
    try:
        rid = vietstock_id(entry.get("id") or entry.get("pdf_url")
                           or entry.get("url") or "")
    except (ValueError, TypeError):
        rid = None
    if rid:
        names.append(f"vietstock-{rid}.pdf")
    if entry.get("title"):
        names.append(_slug(entry["title"]) + ".pdf")
    for name in names:
        candidate = out_dir / name
        if _is_valid_pdf(candidate):
            return candidate
    return None


def process_item(entry: Dict, out_dir: Path, blocked_hosts: set,
                 delay: float = 1.5,
                 manifest_entries: Optional[List[Dict]] = None) -> Dict:
    url = entry.get("pdf_url") or entry.get("url") or ""
    host = urlparse(url).netloc
    # File đã có trong kho thì dùng lại ngay, kể cả khi host đang bị chặn:
    # không cần chạm mạng cho báo cáo đã tải rồi.
    existing = None if entry.get("local_path") else _find_existing(
        entry, out_dir, manifest_entries)
    if existing is not None:
        return _reuse_existing(entry, existing)
    if host and host in blocked_hosts:
        _set_access(entry, "locked",
                    f"Host {host} đã trả 401/403/429 trong lần chạy này; dừng nguồn.")
        return entry
    try:
        src = (entry.get("source") or "").lower()
        if entry.get("local_path"):
            lp = Path(entry["local_path"])
            entry["path"] = str(lp)
            entry["reused"] = True
            entry["bytes"] = lp.stat().st_size
            entry["sha256"] = hashlib.sha256(lp.read_bytes()).hexdigest()
            if lp.suffix.lower() == ".pdf":
                entry.update(_pdf_stats(lp))
            _set_access(entry, "full_text", entry.get("note"))
        elif src == "vietstock" or "vietstock.vn" in url or (entry.get("id") and not url):
            rid = vietstock_id(entry.get("id") or url)
            entry["id"] = rid
            entry["pdf_url"] = f"https://finance.vietstock.vn/downloadedoc/{rid}"
            body = _fetch(entry["pdf_url"], delay=delay)  # luôn GET, HEAD 404
            _save_pdf(entry, body, out_dir, entry.get("name") or f"vietstock-{rid}.pdf")
        elif src == "cafef" or "cafef.vn" in url:
            if entry.get("pdf_url"):
                body = _fetch(entry["pdf_url"], delay=delay)
                _save_pdf(entry, body, out_dir,
                          entry.get("name") or _slug(entry.get("title")) + ".pdf")
            else:
                raw = _fetch(entry["url"], delay=delay)
                pdfs = cafef_pdf_urls(raw)
                if pdfs:
                    entry["pdf_url"] = pdfs[0]
                    body = _fetch(pdfs[0], delay=delay)
                    _save_pdf(entry, body, out_dir,
                              entry.get("name") or _slug(entry.get("title")) + ".pdf")
                else:
                    _set_access(entry, "public_summary",
                                "HTML CafeF không chứa URL PDF mediacdn; chỉ có "
                                "metadata/tóm tắt công khai, không đoán URL.")
        elif url:
            body = _fetch(url, delay=delay)
            _save_pdf(entry, body, out_dir,
                      entry.get("name") or _slug(entry.get("title")) + ".pdf")
        else:
            _set_access(entry, "seen_not_retrieved",
                        "Thiếu id/url/pdf_url/local_path trong discovery JSON.")
    except Blocked as exc:
        if host:
            blocked_hosts.add(host)
        _set_access(entry, "locked", str(exc))
    except Exception as exc:  # lỗi một mục không làm sập cả bộ
        _set_access(entry, "seen_not_retrieved", f"{type(exc).__name__}: {exc}")
    return entry


def run_bundle(items: List[Dict], subject_type: str, subject_value: str,
               out_dir: Path, delay: float = 1.5) -> Dict:
    """Tải theo discovery JSON, khử trùng sha256, ghi manifest.json."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_entries: List[Dict] = []
    old_manifest = out_dir / "manifest.json"
    if old_manifest.exists():
        try:
            loaded = json.loads(old_manifest.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                manifest_entries = loaded.get("entries") or []
        except (OSError, json.JSONDecodeError):
            manifest_entries = []
    entries, blocked = [], set()
    for raw in items:
        entries.append(process_item(normalize_item(raw, subject_type, subject_value),
                                    out_dir, blocked, delay=delay,
                                    manifest_entries=manifest_entries))
    seen_hash: Dict[str, int] = {}
    for idx, entry in enumerate(entries):
        h = entry.get("sha256")
        if h and entry["access_level"] == "full_text":
            if h in seen_hash:
                entry["duplicate_of"] = seen_hash[h]
            else:
                seen_hash[h] = idx
    entries.sort(key=lambda e: (e.get("date") or "9999-99-99"))
    summary: Dict[str, int] = {}
    for entry in entries:
        summary[entry["access_level"]] = summary.get(entry["access_level"], 0) + 1
    manifest = {"subject": {"type": subject_type, "value": subject_value},
                "summary_by_access": summary,
                "summary_reused": sum(1 for e in entries if e.get("reused")),
                "entries": entries}
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
