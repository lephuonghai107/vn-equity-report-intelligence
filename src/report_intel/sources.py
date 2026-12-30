# -*- coding: utf-8 -*-
"""Môi trường crawl đa nguồn: báo cáo doanh nghiệp + ngành từ các CTCK.

Nguyên tắc cứng (xem AGENTS.md): chỉ tài liệu công khai, tôn trọng robots.txt
và giới hạn tốc độ (429/403 dạng rate-limit thì dừng nguồn), không vượt đăng
nhập/paywall/CAPTCHA, User-Agent minh bạch, delay giữa các request.

Lõi CafeF/Vietstock cũ (`downloader_core.py`, lệnh `download`) giữ nguyên;
module này là lớp generic_html cho mọi nguồn trong `config/sources.yaml`,
mỗi nguồn một môi trường `environments/<id>/` với state SQLite riêng.
"""
from __future__ import annotations

import csv
import heapq
import itertools
import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[2]
SOURCES_YAML = ROOT / "config" / "sources.yaml"
SECTORS_YAML = ROOT / "config" / "sectors.yaml"
ENVIRONMENTS_DIR = ROOT / "environments"
REPORTS_DIR = ROOT / "data" / "reports"
USER_AGENT = "VN-Equity-Report-Intelligence/2.0 (research crawler; contact: repo owner)"
BOT_NAME = "vn-equity-report-intelligence"
FILE_EXTS = (".pdf", ".docx", ".xlsx", ".doc", ".xls")
CATEGORIES = ("company", "industry", "market", "strategy", "macro", "technical", "other")
MAX_HTML_BYTES = 3_000_000

LogFn = Callable[[str], None]


# ------------------------------------------------------------------ helpers
def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text or "")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.replace("đ", "d").replace("Đ", "D")


def norm(text: str) -> str:
    """Chuẩn hóa để khớp từ khóa: bỏ dấu, thường hóa, gộp khoảng trắng."""
    return re.sub(r"\s+", " ", re.sub(r"[-_/]+", " ", strip_accents(text or "").lower())).strip()


def slugify(text: str, max_len: int = 80) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")
    return (slug[:max_len].rstrip("-") or "bao-cao")


def _load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:  # pragma: no cover - môi trường thiếu dep
        raise RuntimeError(
            "Thiếu PyYAML: chạy `python -m pip install -r requirements.txt` trước."
        ) from exc
    if not path.exists():
        raise RuntimeError(f"Không thấy file cấu hình: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError(f"File cấu hình không hợp lệ (cần mapping ở gốc): {path}")
    return data


# ------------------------------------------------------------------- models
@dataclass
class Seed:
    url: str
    category: str = "all"


@dataclass
class Source:
    id: str
    name: str
    type: str = "broker"               # aggregator | broker
    adapter: str = "generic_html"      # legacy_core | generic_html
    categories: List[str] = field(default_factory=list)
    seeds: List[Seed] = field(default_factory=list)
    allowed_domains: List[str] = field(default_factory=list)
    access: str = "public"             # public | login_maybe
    seed_status: str = "candidate_seed"  # legacy_core | verified_seed | candidate_seed
    delay_seconds: float = 1.5
    enabled: bool = True
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Sector:
    id: str
    name: str
    keywords: List[str] = field(default_factory=list)


@dataclass
class ReportCandidate:
    source_id: str
    category: str = "other"
    title: str = ""
    detail_url: str = ""
    file_url: str = ""
    ticker: str = ""
    sector: str = ""
    report_date: str = ""
    status: str = "candidate"  # candidate|downloaded|skipped_cached|invalid|detail_only|dry_run
    local_file: str = ""
    sha256: str = ""

    @property
    def key(self) -> str:
        return self.file_url or self.detail_url


@dataclass
class CrawlFilters:
    categories: List[str] = field(default_factory=list)
    tickers: List[str] = field(default_factory=list)
    sectors: List[str] = field(default_factory=list)   # sector id đã resolve
    keywords: List[str] = field(default_factory=list)


def load_sources(path: Optional[Path] = None) -> List[Source]:
    data = _load_yaml(path or SOURCES_YAML)
    out: List[Source] = []
    seen = set()
    for raw in data.get("sources") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            raise RuntimeError(f"Mục nguồn không hợp lệ trong {path or SOURCES_YAML}: {raw!r}")
        sid = str(raw["id"]).strip()
        if sid in seen:
            raise RuntimeError(f"Trùng id nguồn trong registry: {sid}")
        seen.add(sid)
        seeds = []
        for s in raw.get("seeds") or []:
            if isinstance(s, str):
                seeds.append(Seed(url=s))
            elif isinstance(s, dict) and s.get("url"):
                seeds.append(Seed(url=str(s["url"]), category=str(s.get("category") or "all")))
        out.append(Source(
            id=sid, name=str(raw.get("name") or sid),
            type=str(raw.get("type") or "broker"),
            adapter=str(raw.get("adapter") or "generic_html"),
            categories=[str(c) for c in raw.get("categories") or []],
            seeds=seeds,
            allowed_domains=[str(d).lower() for d in raw.get("allowed_domains") or []],
            access=str(raw.get("access") or "public"),
            seed_status=str(raw.get("seed_status") or "candidate_seed"),
            delay_seconds=float(raw.get("delay_seconds") or 1.5),
            enabled=bool(raw.get("enabled", True)),
            notes=str(raw.get("notes") or ""),
        ))
    return out


def load_sectors(path: Optional[Path] = None) -> List[Sector]:
    data = _load_yaml(path or SECTORS_YAML)
    return [Sector(id=str(s["id"]), name=str(s.get("name") or s["id"]),
                   keywords=[str(k) for k in s.get("keywords") or []])
            for s in data.get("sectors") or [] if isinstance(s, dict) and s.get("id")]


def resolve_sector_ids(tokens: Sequence[str], sectors: Sequence[Sector]) -> List[str]:
    """--sectors ban-le -> ban-le-tieu-dung (khớp id đầy đủ hoặc tiền tố)."""
    out: List[str] = []
    for tok in tokens:
        t = slugify(tok)
        hits = [s.id for s in sectors if s.id == t or s.id.startswith(t + "-")]
        if not hits:
            raise RuntimeError(
                f"Không có ngành '{tok}'. Ngành hợp lệ: {', '.join(s.id for s in sectors)}")
        out.extend(h for h in hits if h not in out)
    return out


# -------------------------------------------------------------- phân loại
_CATEGORY_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    ("technical", ("phan tich ky thuat", "technical analysis", "technical report",
                   "tin hieu ky thuat", "diem nhan ky thuat", "technical view")),
    ("macro", ("vi mo", "macro", "kinh te vi mo", "lam phat", "lai suat dieu hanh",
               "gdp", "cpi", "ty gia")),
    ("strategy", ("chien luoc", "strategy", "outlook", "trien vong thi truong",
                  "danh muc khuyen nghi", "portfolio strategy")),
    ("industry", ("bao cao nganh", "phan tich nganh", "sector report", "sector update",
                  "industry report", "industry update", "nganh ", "sector ", "industry ")),
    ("market", ("bao cao thi truong", "market daily", "daily market", "tong ket thi truong",
                "nhan dinh thi truong", "market report", "morning note", "ban tin thi truong")),
]
_TICKER_STOP = {"PDF", "USD", "VND", "GDP", "CPI", "PMI", "FED", "EPS", "ROE", "ROA",
                "IPO", "ETF", "HOSE", "HNX", "UPCOM", "CEO", "CFO", "ESG", "AI",
                "Q1", "Q2", "Q3", "Q4", "F1", "F2", "THE", "AND", "FOR", "NEW"}


def detect_ticker(title: str, url: str = "") -> str:
    """Mã 3 ký tự viết hoa đứng độc lập trong tiêu đề (ưu tiên) hoặc URL."""
    for text in (title or "", unquote(url or "")):
        for tok in re.findall(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9]{2})(?![A-Za-z0-9])", text):
            if tok not in _TICKER_STOP and not tok.isdigit():
                return tok
    return ""


def classify_category(title: str, url: str = "", hint: str = "") -> str:
    hay = norm(f"{title} {unquote(url)}")
    for category, keys in _CATEGORY_RULES:
        if any(k in hay for k in keys):
            return category
    if detect_ticker(title, url):
        return "company"
    if hint in CATEGORIES and hint != "all":
        return hint
    if any(k in hay for k in ("bao cao", "phan tich", "research", "report", "khuyen nghi")):
        return "company"
    return "other"


def detect_sector(title: str, url: str, sectors: Sequence[Sector]) -> str:
    hay = norm(f"{title} {unquote(url)}")
    best, best_len = "", 0
    for sector in sectors:
        for kw in sector.keywords:
            k = norm(kw)
            if len(k) >= 3 and k in hay and len(k) > best_len:
                best, best_len = sector.id, len(k)
    return best


def parse_report_date(title: str, url: str = "") -> str:
    """Ngày báo cáo từ tiêu đề/URL: ISO yyyy-mm-dd, hoặc yyyy-mm nếu chỉ có tháng."""
    text = f"{title} {unquote(url)}"
    m = re.search(r"\b(20\d{2})[-_/](0[1-9]|1[0-2])[-_/](0[1-9]|[12]\d|3[01])\b", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"\b(0[1-9]|[12]\d|3[01])[-/.](0[1-9]|1[0-2])[-/.](20\d{2})\b", text)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    m = re.search(r"/(20\d{2})/(0[1-9]|1[0-2])/", unquote(url))
    if m:  # wp-content/uploads/YYYY/MM/ — chỉ biết tháng, không bịa ngày
        return f"{m.group(1)}-{m.group(2)}"
    return ""


# ------------------------------------------------------------- trích liên kết
_DETAIL_KEYS = ("bao cao", "phan tich", "research", "company", "sector", "nganh",
                "doanh nghiep", "report", "outlook", "chien luoc", "vi mo",
                "thi truong", "khuyen nghi", "cap nhat")
_JUNK_KEYS = ("login", "dang nhap", "sign in", "tuyen dung", "career", "dieu khoan",
              "terms", "privacy", "bao mat", "lien he", "contact", "gioi thieu",
              "about", "faq", "huong dan", "mo tai khoan", "register", "dang ky",
              "forgot", "quen mat khau", "logout", "facebook.com", "youtube.com",
              # Điều hướng/dữ liệu, không phải báo cáo phân tích (rút từ dry-run Vietstock 29/12):
              "bao cao tai chinh", "bao cao thuong nien", "bao cao quan tri",
              "/nganh/", "/tai-lieu/", "/truy-xuat-du-lieu/", "/vi-mo/",
              "ban do nganh", "ban do thi truong", "dichvu.", "phan nganh",
              "phuong phap luan", "/chi-so-nganh", "bao cao phan tich ve lao",
              "/lich-su-kien", "/doanh-nghiep-a-z", "/chu-de/", "/chung-khoan-phai-sinh/",
              "so-sanh-gia-co-phieu", "thong-ke-giao-dich", "ho-so-doanh-nghiep",
              "lanh-dao-doanh-nghiep", "/doanh-nghiep.htm", "/doanh-nghiep.chn",
              "du-lieu-doanh-nghiep", "/thi-truong.chn", "kinh-te-nganh.htm",
              "cong bo thong tin", "doanh nghiep a-z", "languageid=2",
              "linkedin.com", "zalo", "telegram", "mailto:", "tel:", "javascript:")


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Tuple[str, str]] = []
        self.title = ""
        self._href: Optional[str] = None
        self._text: List[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href") or ""
            self._text = []
        elif tag == "title":
            self._in_title = True

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
        if self._in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href, self._text = None, []
        elif tag == "title":
            self._in_title = False


def parse_page(html: str) -> Tuple[str, List[Tuple[str, str]]]:
    parser = _LinkParser()
    try:
        parser.feed(html or "")
    except Exception:
        pass
    return " ".join(parser.title.split()), parser.links


def extract_links(html: str, base_url: str) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """Trả (file_links, detail_links): mỗi mục (url tuyệt đối, tiêu đề liên kết)."""
    _, raw = parse_page(html)
    files: Dict[str, str] = {}
    details: Dict[str, str] = {}
    for href, text in raw:
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = urljoin(base_url, href.strip())
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            continue
        hay = norm(f"{text} {unquote(url)}")
        if any(k in hay or k in url.lower() for k in _JUNK_KEYS):
            continue
        if re.match(r"^/[a-z0-9-]{40,}-\d{10,}\.chn$", parsed.path.lower()):
            continue  # bài tin tức, không phải trang chi tiết báo cáo
        path = parsed.path.lower()
        if path.endswith(FILE_EXTS):
            files.setdefault(url, text)
        elif any(k in hay for k in _DETAIL_KEYS):
            details.setdefault(url, text)
    return sorted(files.items()), sorted(details.items())


def detail_score(url: str) -> int:
    """Trang chi tiết báo cáo thật (CafeF /du-lieu/report/, Vietstock /bao-cao-phan-tich/<id>/)
    phải đi trước link điều hướng, nếu không ngân sách trang bị ăn hết."""
    path = unquote(urlparse(url).path.lower())
    if "/du-lieu/report/" in path or re.search(r"/bao-cao-phan-tich/\d+/", path):
        return 3
    if any(k in path for k in ("bao-cao-nganh", "bao-cao-doanh-nghiep", "bao-cao-chuyen-de")):
        return 2
    if "bao-cao" in path or "research" in path:
        return 1
    return 0


def domain_allowed(url: str, allowed_domains: Sequence[str]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    if not allowed_domains:
        return True
    return any(host == d or host.endswith("." + d) for d in allowed_domains)


def generate_pagination_urls(url: str, max_pages: int) -> List[str]:
    """Biến thể phân trang phổ biến: ?page=N, /page/N, trang-N (giới hạn max_pages)."""
    out: List[str] = []
    if max_pages <= 1:
        return out
    base = url.rstrip("/")
    sep = "&" if "?" in url else "?"
    for n in range(2, max_pages + 1):
        out.append(f"{url}{sep}page={n}")
        out.append(f"{base}/page/{n}")
        out.append(re.sub(r"(trang[-_]?)(\d+)", rf"\g<1>{n}", url) if re.search(r"trang[-_]?\d+", url)
                   else f"{base}/trang-{n}")
    # khử trùng, giữ thứ tự; BFS vẫn bị chặn bởi tổng max_pages trang đã fetch
    return list(dict.fromkeys(u for u in out if u != url))


# ------------------------------------------------------------------ robots
class RobotsRules:
    """robots.txt tối giản: nhóm user-agent * và tên bot; rule dài nhất thắng."""

    def __init__(self, text: str = "") -> None:
        self.rules: List[Tuple[str, bool]] = []  # (prefix, allow)
        agents: List[str] = []
        seen_rule = False
        for line in (text or "").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, _, value = line.partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                if seen_rule:  # nhóm mới bắt đầu sau khi nhóm trước đã có rule
                    agents, seen_rule = [], False
                agents.append(value.lower())
            elif key in ("disallow", "allow"):
                seen_rule = True
                if value and any(a in ("*", BOT_NAME) for a in agents):
                    self.rules.append((value, key == "allow"))

    def can_fetch(self, url: str) -> bool:
        path = urlparse(url).path or "/"
        best_len, allowed = -1, True
        for prefix, allow in self.rules:
            pat = prefix.rstrip("*")
            if pat and path.startswith(pat) and len(pat) > best_len:
                best_len, allowed = len(pat), allow
        return allowed


class RateLimited(Exception):
    """429 hoặc 403 dạng rate-limit: dừng nguồn, không thử lại dồn dập."""


class HttpClient:
    """GET có delay + timeout + User-Agent minh bạch; session tiêm được để test."""

    def __init__(self, delay: float = 1.5, timeout: float = 15.0, session=None,
                 log: LogFn = print) -> None:
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.log = log
        self._last = 0.0
        self._robots: Dict[str, RobotsRules] = {}
        if session is None:
            import requests  # dep đã có trong requirements.txt
            session = requests.Session()
        self.session = session

    def _wait(self) -> None:
        if self.delay > 0:
            gap = self.delay - (time.monotonic() - self._last)
            if gap > 0:
                time.sleep(gap)
        self._last = time.monotonic()

    def get(self, url: str, stream: bool = False):
        self._wait()
        resp = self.session.get(url, headers={"User-Agent": USER_AGENT},
                                timeout=self.timeout, stream=stream)
        if resp.status_code == 429:
            raise RateLimited(f"429 Too Many Requests tại {url}")
        if resp.status_code == 403:
            body = ""
            try:
                body = (resp.text or "")[:2000].lower()
            except Exception:
                pass
            if resp.headers.get("Retry-After") or any(
                    k in body for k in ("rate limit", "too many", "temporarily blocked")):
                raise RateLimited(f"403 dạng rate-limit tại {url}")
        return resp

    def robots_for(self, url: str) -> RobotsRules:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            rules = RobotsRules("")
            try:
                resp = self.get(origin + "/robots.txt")
                if resp.status_code == 200:
                    rules = RobotsRules(resp.text or "")
            except RateLimited:
                raise
            except Exception as exc:
                self.log(f"  [robots] không đọc được {origin}/robots.txt ({exc}); "
                         "coi như không cấm nhưng vẫn giữ delay.")
            self._robots[origin] = rules
        return self._robots[origin]

    def allowed_by_robots(self, url: str) -> bool:
        return self.robots_for(url).can_fetch(url)


def _read_capped(resp, cap: int = MAX_HTML_BYTES) -> str:
    """Đọc tối đa cap byte HTML; không tải trọn file lớn/PDF khi probe."""
    content = getattr(resp, "content", b"") or b""
    if not content and getattr(resp, "text", ""):
        return resp.text[:cap]
    return content[:cap].decode("utf-8", errors="ignore")


# --------------------------------------------------------------- discovery
def discover_sitemap_urls(client: HttpClient, source: Source, log: LogFn,
                          max_sitemaps: int = 5, max_urls: int = 200) -> List[str]:
    """sitemap.xml (kể cả sitemap index 1 cấp) -> URL chứa từ khóa báo cáo/file."""
    origins = []
    for seed in source.seeds:
        p = urlparse(seed.url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in origins:
            origins.append(origin)
    queue = deque(f"{o}/sitemap.xml" for o in origins)
    found: List[str] = []
    fetched = 0
    while queue and fetched < max_sitemaps and len(found) < max_urls:
        url = queue.popleft()
        if not domain_allowed(url, source.allowed_domains):
            continue
        try:
            if not client.allowed_by_robots(url):
                log(f"  [discovery] robots cấm {url}, bỏ qua.")
                continue
            resp = client.get(url)
        except RateLimited:
            raise
        except Exception as exc:
            log(f"  [discovery] sitemap lỗi {url}: {exc}")
            continue
        fetched += 1
        if resp.status_code != 200:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", _read_capped(resp))
        for loc in locs:
            loc = loc.replace("&amp;", "&")
            if loc.lower().endswith(".xml") and "sitemap" in loc.lower():
                if fetched + len(queue) < max_sitemaps:
                    queue.append(loc)
            elif domain_allowed(loc, source.allowed_domains):
                hay = norm(unquote(loc))
                if loc.lower().split("?")[0].endswith(FILE_EXTS) or \
                        any(k in hay for k in _DETAIL_KEYS):
                    found.append(loc)
    return found[:max_urls]


def discover_wp_json(client: HttpClient, source: Source, log: LogFn) -> List[Tuple[str, str]]:
    """WordPress REST search nếu site là WP; không phải WP thì trả rỗng lặng lẽ."""
    out: List[Tuple[str, str]] = []
    origins = []
    for seed in source.seeds:
        p = urlparse(seed.url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in origins:
            origins.append(origin)
    for origin in origins:
        url = (f"{origin}/wp-json/wp/v2/search"
               "?search=b%C3%A1o%20c%C3%A1o%20ph%C3%A2n%20t%C3%ADch&per_page=20")
        if not domain_allowed(url, source.allowed_domains):
            continue
        try:
            if not client.allowed_by_robots(url):
                continue
            resp = client.get(url)
            if resp.status_code != 200:
                continue
            items = json.loads(_read_capped(resp))
        except RateLimited:
            raise
        except Exception:
            continue
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and item.get("url"):
                    out.append((str(item["url"]), str(item.get("title") or "")))
    if out:
        log(f"  [discovery] wp-json tìm thấy {len(out)} mục.")
    return out


# ------------------------------------------------------------ state / dedup
class EnvState:
    """SQLite riêng từng môi trường: environments/<id>/state.sqlite + metadata xuất kèm."""

    def __init__(self, env_dir: Path) -> None:
        env_dir.mkdir(parents=True, exist_ok=True)
        self.env_dir = env_dir
        self.db_path = env_dir / "state.sqlite"
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS reports ("
                " url TEXT, file_url TEXT, title TEXT, category TEXT, ticker TEXT,"
                " sector TEXT, report_date TEXT, local_file TEXT, sha256 TEXT,"
                " status TEXT, first_seen TEXT,"
                " PRIMARY KEY (file_url, url))")

    def known_local_file(self, file_url: str) -> Optional[Path]:
        """File đã tải cho URL này nếu còn tồn tại và hợp lệ trong kho.

        State ghi đã tải nhưng file đã bị xóa/hỏng thì trả None để tải lại,
        không dùng lại một bản ghi rỗng.
        """
        if not file_url:
            return None
        with sqlite3.connect(self.db_path) as con:
            row = con.execute(
                "SELECT local_file FROM reports WHERE file_url=? "
                "AND status IN ('downloaded','skipped_cached') "
                "AND local_file IS NOT NULL AND local_file != ''",
                (file_url,)).fetchone()
        if not row:
            return None
        path = Path(row[0])
        if not path.is_file() or path.stat().st_size == 0:
            return None
        ext = path.suffix.lower()
        try:
            head = path.read_bytes()[:16]
        except OSError:
            return None
        return path if magic_ok(ext, head) else None

    def known_downloaded(self, file_url: str) -> bool:
        return self.known_local_file(file_url) is not None

    def upsert(self, cand: ReportCandidate) -> None:
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                "INSERT INTO reports (url,file_url,title,category,ticker,sector,"
                "report_date,local_file,sha256,status,first_seen) VALUES (?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(file_url,url) DO UPDATE SET title=excluded.title,"
                " category=excluded.category, ticker=excluded.ticker, sector=excluded.sector,"
                " report_date=excluded.report_date, local_file=excluded.local_file,"
                " sha256=excluded.sha256, status=excluded.status",
                (cand.detail_url, cand.file_url, cand.title, cand.category, cand.ticker,
                 cand.sector, cand.report_date, cand.local_file, cand.sha256,
                 cand.status, date.today().isoformat()))

    def export_metadata(self, source_id: str) -> Tuple[Path, Path]:
        with sqlite3.connect(self.db_path) as con:
            con.row_factory = sqlite3.Row
            rows = [dict(r) for r in con.execute(
                "SELECT * FROM reports ORDER BY first_seen, title")]
        for r in rows:
            r["source_id"] = source_id
        json_path = self.env_dir / "metadata.json"
        json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        csv_path = self.env_dir / "metadata.csv"
        fields = ["source_id", "category", "ticker", "sector", "report_date", "title",
                  "url", "file_url", "local_file", "sha256", "status", "first_seen"]
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return csv_path, json_path


def magic_ok(ext: str, head: bytes) -> bool:
    """Cùng chuẩn lõi cũ: PDF %PDF-, DOCX/XLSX PK, DOC/XLS OLE hoặc PK."""
    ext = ext.lower()
    if ext == ".pdf":
        return head.startswith(b"%PDF-")
    if ext in (".docx", ".xlsx"):
        return head.startswith(b"PK")
    if ext in (".doc", ".xls"):
        return head.startswith(b"\xd0\xcf\x11\xe0") or head.startswith(b"PK")
    return False


def candidate_matches(cand: ReportCandidate, filters: CrawlFilters) -> bool:
    if filters.categories and cand.category not in filters.categories:
        return False
    hay_title_url = f"{cand.title} {unquote(cand.file_url)} {unquote(cand.detail_url)}"
    if filters.tickers:
        upper = hay_title_url.upper()
        if not any(re.search(rf"(?<![A-Z0-9]){re.escape(t)}(?![A-Z0-9])", upper)
                   for t in filters.tickers):
            return False
    if filters.sectors and cand.sector not in filters.sectors:
        return False
    if filters.keywords:
        hay = norm(hay_title_url)
        if not any(norm(k) in hay for k in filters.keywords):
            return False
    return True


def _make_candidate(source: Source, title: str, detail_url: str, file_url: str,
                    hint: str, sectors: Sequence[Sector]) -> ReportCandidate:
    clean_title = " ".join((title or "").split()) or slugify(
        Path(urlparse(file_url or detail_url).path).stem).replace("-", " ")
    return ReportCandidate(
        source_id=source.id,
        category=classify_category(clean_title, file_url or detail_url, hint),
        title=clean_title, detail_url=detail_url, file_url=file_url,
        ticker=detect_ticker(clean_title, file_url or detail_url),
        sector=detect_sector(clean_title, file_url or detail_url, sectors),
        report_date=parse_report_date(clean_title, file_url or detail_url),
    )


# ------------------------------------------------------------------- crawl

def _existing_download_for_url(root: Path, file_url: str) -> Optional[Path]:
    """Cùng một file_url đã tải ở môi trường nguồn khác thì dùng lại file đó."""
    if not file_url:
        return None
    env_root = root / "environments"
    if not env_root.exists():
        return None
    for db_path in sorted(env_root.glob("*/state.sqlite")):
        try:
            with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as con:
                row = con.execute(
                    "SELECT local_file FROM reports WHERE file_url=? "
                    "AND status IN ('downloaded','skipped_cached') "
                    "AND local_file IS NOT NULL AND local_file != ''",
                    (file_url,)).fetchone()
        except sqlite3.Error:
            continue
        if not row:
            continue
        path = Path(row[0])
        if path.is_file() and path.stat().st_size > 0:
            try:
                head = path.read_bytes()[:16]
            except OSError:
                continue
            if magic_ok(path.suffix.lower(), head):
                return path
    return None


def _download_candidate(client: HttpClient, cand: ReportCandidate, root: Path,
                        log: LogFn) -> None:
    ext = Path(urlparse(cand.file_url).path).suffix.lower() or ".pdf"
    group = cand.ticker or cand.sector or "_chung"
    folder = root / "data" / "reports" / cand.source_id / cand.category / group
    folder.mkdir(parents=True, exist_ok=True)
    prefix = cand.report_date or date.today().isoformat()
    dest = folder / f"{prefix}_{slugify(cand.title)}{ext}"
    if dest.exists() and dest.stat().st_size > 0 \
            and magic_ok(ext, dest.read_bytes()[:16]):
        # File đã có trong kho: dùng lại, không tải mới.
        cand.local_file = str(dest)
        cand.sha256 = hashlib.sha256(dest.read_bytes()).hexdigest()
        cand.status = "skipped_cached"
        return
    resp = client.get(cand.file_url, stream=True)
    if resp.status_code != 200:
        cand.status = "invalid"
        log(f"  [tải] HTTP {resp.status_code} tại {cand.file_url}")
        return
    content = getattr(resp, "content", b"") or b""
    if not content and hasattr(resp, "iter_content"):
        content = b"".join(resp.iter_content(chunk_size=65536))
    if not magic_ok(ext, content[:16]):
        cand.status = "invalid"
        log(f"  [tải] magic bytes không khớp {ext}, không lưu: {cand.file_url}")
        return
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(content)
    tmp.replace(dest)
    cand.local_file = str(dest)
    cand.sha256 = hashlib.sha256(content).hexdigest()
    cand.status = "downloaded"


def crawl_source(source: Source, filters: Optional[CrawlFilters] = None, *,
                 root: Path = ROOT, max_reports: int = 20, max_pages: int = 10,
                 max_depth: int = 3, dry_run: bool = False,
                 delay: Optional[float] = None, timeout: float = 15.0,
                 discovery: bool = True, session=None,
                 sectors: Optional[Sequence[Sector]] = None,
                 log: LogFn = print) -> dict:
    """BFS giới hạn depth/pages/reports trong 1 môi trường nguồn.

    Trả summary dict; nguồn lỗi/rate-limit chỉ dừng nguồn này (crawl-all chạy tiếp).
    """
    filters = filters or CrawlFilters()
    sectors = list(sectors) if sectors is not None else load_sectors()
    client = HttpClient(delay=source.delay_seconds if delay is None else delay,
                        timeout=timeout, session=session, log=log)
    env_dir = root / "environments" / source.id
    state = EnvState(env_dir)
    summary = {"source": source.id, "pages_fetched": 0, "candidates": 0,
               "downloaded": 0, "skipped_cached": 0, "detail_only": 0,
               "invalid": 0, "errors": 0, "stopped_reason": "", "items": []}
    candidates: Dict[str, ReportCandidate] = {}
    queue: list = []
    _seq = itertools.count()
    _cat_rank = {"industry": 0, "strategy": 1, "macro": 1, "market": 1}

    def push(url: str, depth: int, hint: str, title: str = "") -> None:
        rank = _cat_rank.get(classify_category(title, url, hint), 2)
        heapq.heappush(queue, (depth, rank, -detail_score(url), next(_seq),
                               url, hint))

    visited = set()
    seed_urls = {seed.url for seed in source.seeds}
    pagination_done = set()
    retried_seeds = set()
    for seed in source.seeds:
        push(seed.url, 0, seed.category)

    def add_candidate(cand: ReportCandidate) -> None:
        if cand.key and cand.key not in candidates and candidate_matches(cand, filters):
            # Lọc theo mã: tiêu đề/URL chứa đúng một mã trong bộ lọc thì gán
            # mã đó, tránh detect_ticker bắt nhầm mã khác đứng trước.
            if filters.tickers and cand.ticker not in filters.tickers:
                hay = f"{cand.title} {unquote(cand.file_url)} {unquote(cand.detail_url)}".upper()
                hits = [t for t in filters.tickers
                        if re.search(rf"(?<![A-Z0-9]){re.escape(t)}(?![A-Z0-9])", hay)]
                if len(hits) == 1:
                    cand.ticker = hits[0]
                    if cand.category == "other":
                        cand.category = "company"
            candidates[cand.key] = cand

    try:
        if discovery and source.adapter == "legacy_core":
            log("  [discovery] nguồn legacy_core: bỏ qua sitemap/wp-json, "
                "đi thẳng từ seed listing (lõi cũ `download` là đường chính).")
        elif discovery:
            for url in discover_sitemap_urls(client, source, log):
                if url.lower().split("?")[0].endswith(FILE_EXTS):
                    add_candidate(_make_candidate(source, "", "", url, "all", sectors))
                else:
                    push(url, 1, "all")
            for url, title in discover_wp_json(client, source, log):
                if domain_allowed(url, source.allowed_domains):
                    add_candidate(_make_candidate(source, title, url, "", "all", sectors))
                    push(url, 1, "all")

        while queue and summary["pages_fetched"] < max_pages \
                and len(candidates) < max_reports * 10:
            depth, _rank, _score, _n, url, hint = heapq.heappop(queue)
            if url in visited or not domain_allowed(url, source.allowed_domains):
                continue
            visited.add(url)
            if not client.allowed_by_robots(url):
                log(f"  [robots] cấm {url}, bỏ qua (không vượt).")
                continue
            try:
                resp = client.get(url)
            except RateLimited:
                raise
            except Exception as exc:
                if url in seed_urls and url not in retried_seeds:
                    retried_seeds.add(url)
                    visited.discard(url)
                    push(url, depth, hint)
                    log(f"  [thử lại seed 1 lần] {url}: {exc}")
                    continue
                summary["errors"] += 1
                log(f"  [lỗi] {url}: {exc}")
                continue
            summary["pages_fetched"] += 1
            if resp.status_code != 200:
                summary["errors"] += 1
                log(f"  [HTTP {resp.status_code}] {url}")
                continue
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "pdf" in ctype or url.lower().split("?")[0].endswith(FILE_EXTS):
                add_candidate(_make_candidate(source, "", "", url, hint, sectors))
                continue
            html = _read_capped(resp)
            page_title, _ = parse_page(html)
            file_links, detail_links = extract_links(html, url)
            for file_url, text in file_links:
                if domain_allowed(file_url, source.allowed_domains):
                    title = text if len(text) >= 8 else (page_title if depth >= 1 else text)
                    add_candidate(_make_candidate(source, title, url, file_url, hint, sectors))
                else:
                    log(f"  [ngoài allowed_domains] bỏ file {file_url}")
            for detail_url, text in detail_links:
                if not domain_allowed(detail_url, source.allowed_domains):
                    continue
                add_candidate(_make_candidate(source, text, detail_url, "", hint, sectors))
                if depth < max_depth and detail_url not in visited:
                    push(detail_url, depth + 1, hint, text)
            # Phân trang: chỉ sinh biến thể sau khi seed listing tải thành công
            # và có liên kết, xếp sau trang chi tiết để không ăn ngân sách trang.
            if url in seed_urls and hint != "all" and url not in pagination_done \
                    and (file_links or detail_links):
                pagination_done.add(url)
                for page_url in generate_pagination_urls(url, min(max_pages, 5)):
                    if page_url not in visited:
                        push(page_url, 2, hint)
    except RateLimited as exc:
        summary["stopped_reason"] = str(exc)
        log(f"  [DỪNG NGUỒN] {exc}. Tôn trọng giới hạn tốc độ, không thử lại dồn dập.")

    # Ưu tiên ứng viên có file trực tiếp, rồi tới trang chi tiết.
    ordered = sorted(candidates.values(),
                     key=lambda c: (not c.file_url, -detail_score(c.detail_url), c.title))
    detail_with_file = {c.detail_url for c in ordered if c.file_url and c.detail_url}
    ordered = [c for c in ordered
               if c.file_url or c.detail_url not in detail_with_file]
    taken = 0
    for cand in ordered:
        if taken >= max_reports:
            break
        taken += 1
        existing = None
        if cand.file_url:
            existing = state.known_local_file(cand.file_url) \
                or _existing_download_for_url(root, cand.file_url)
        if not cand.file_url:
            cand.status = "detail_only"
            summary["detail_only"] += 1
        elif existing is not None:
            cand.local_file = str(existing)
            cand.sha256 = hashlib.sha256(existing.read_bytes()).hexdigest()
            cand.status = "skipped_cached"
            summary["skipped_cached"] += 1
        elif dry_run:
            cand.status = "dry_run"
        else:
            try:
                if client.allowed_by_robots(cand.file_url):
                    _download_candidate(client, cand, root, log)
                else:
                    cand.status = "invalid"
                    log(f"  [robots] cấm file {cand.file_url}, không tải.")
            except RateLimited as exc:
                cand.status = "invalid"
                summary["stopped_reason"] = str(exc)
                log(f"  [DỪNG NGUỒN] {exc}")
                state.upsert(cand)
                summary["items"].append(asdict(cand))
                break
            except Exception as exc:
                cand.status = "invalid"
                summary["errors"] += 1
                log(f"  [tải lỗi] {cand.file_url}: {exc}")
            if cand.status == "downloaded":
                summary["downloaded"] += 1
            elif cand.status == "skipped_cached":
                summary["skipped_cached"] += 1
            elif cand.status == "invalid":
                summary["invalid"] += 1
        state.upsert(cand)
        summary["items"].append(asdict(cand))
        log(f"  [{cand.status}] {cand.category} | {cand.ticker or cand.sector or '-'} | "
            f"{cand.title[:90]} | {cand.file_url or cand.detail_url}")
    summary["candidates"] = len(summary["items"])
    state.export_metadata(source.id)
    return summary


# ------------------------------------------------------------------ doctor
@dataclass
class DoctorSeedResult:
    source_id: str
    seed_url: str
    category: str = "all"
    status_code: Optional[int] = None
    final_url: str = ""
    content_type: str = ""
    file_links: int = 0
    detail_links: int = 0
    robots_allowed: Optional[bool] = None
    error: str = ""


def doctor_source(source: Source, *, timeout: float = 15.0,
                  delay: Optional[float] = None, session=None,
                  log: LogFn = print) -> List[DoctorSeedResult]:
    """Probe mỗi seed đúng 1 GET (+ robots.txt mỗi domain), không tải PDF."""
    client = HttpClient(delay=source.delay_seconds if delay is None else delay,
                        timeout=timeout, session=session, log=log)
    results: List[DoctorSeedResult] = []
    for seed in source.seeds:
        result = DoctorSeedResult(source_id=source.id, seed_url=seed.url,
                                  category=seed.category)
        try:
            result.robots_allowed = client.allowed_by_robots(seed.url)
            if result.robots_allowed is False:
                result.error = "robots.txt cấm seed này; không fetch."
                results.append(result)
                continue
            resp = client.get(seed.url)
            result.status_code = resp.status_code
            result.final_url = str(getattr(resp, "url", "") or seed.url)
            result.content_type = (resp.headers.get("Content-Type") or "").split(";")[0]
            if resp.status_code == 200 and "pdf" not in result.content_type:
                files, details = extract_links(_read_capped(resp), result.final_url)
                result.file_links = len(files)
                result.detail_links = len(details)
        except RateLimited as exc:
            result.error = str(exc)
        except Exception as exc:
            result.error = f"{type(exc).__name__}: {exc}"
        results.append(result)
    return results


# ------------------------------------------------------------- environments
def _env_readme(source: Source) -> str:
    seeds = "\n".join(f"- `{s.url}` (category: {s.category})" for s in source.seeds)
    legacy = ("\n> Nguồn này dùng lõi cũ: lệnh `download` (CafeF/Vietstock song song, "
              "Selenium fallback) vẫn là đường chính cho báo cáo theo mã; `crawl` generic "
              "chỉ bổ sung phân loại ngành/thị trường.\n") if source.adapter == "legacy_core" else ""
    return f"""# Môi trường crawl: {source.name} (`{source.id}`)

- Loại nguồn: {source.type} | adapter: {source.adapter} | access: {source.access}
- Trạng thái seed: **{source.seed_status}** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: {", ".join(source.categories)} (+ technical/other khi phân loại)
- allowed_domains: {", ".join(source.allowed_domains)}
- Delay mặc định: {source.delay_seconds}s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.
{legacy}
## Seed

{seeds}

Ghi chú: {source.notes}

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source {source.id}
python -m report_intel.cli crawl --source {source.id} --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source {source.id} --tickers DHC,BCM --max-reports 20
# hoặc: environments/{source.id}/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/{source.id}/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/{source.id}/state.sqlite` (không commit).
- Dữ liệu đã có thì sử dụng lại, không tải mới: file hợp lệ đã nằm trong kho,
  hoặc cùng file_url đã tải ở môi trường nguồn khác, đều tính là
  `skipped_cached`. State ghi đã tải nhưng file không còn/không hợp lệ thì
  mới tải lại đúng file đó.
- Metadata xuất mỗi lần chạy: `environments/{source.id}/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
"""


def init_environments(root: Path = ROOT, sources: Optional[Sequence[Source]] = None,
                      log: LogFn = print) -> List[Path]:
    """Sinh environments/<id>/ cho từng nguồn + environments/README.md tổng quan."""
    import yaml  # type: ignore
    sources = list(sources) if sources is not None else load_sources(root / "config" / "sources.yaml")
    env_root = root / "environments"
    env_root.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []
    for source in sources:
        env_dir = env_root / source.id
        env_dir.mkdir(parents=True, exist_ok=True)
        (env_dir / "README.md").write_text(_env_readme(source), encoding="utf-8")
        (env_dir / "source.yaml").write_text(
            "# Bản sao mục registry của nguồn này từ config/sources.yaml (sinh bởi `envs init`).\n"
            + yaml.safe_dump(source.to_dict(), allow_unicode=True, sort_keys=False),
            encoding="utf-8")
        (env_dir / "run.bat").write_text(
            "@echo off\r\n"
            "rem Chạy crawl riêng nguồn này; tham số truyền thẳng cho lệnh crawl.\r\n"
            "cd /d \"%~dp0..\\..\"\r\n"
            f"python -m report_intel.cli crawl --source {source.id} %*\r\n",
            encoding="utf-8")
        run_sh = env_dir / "run.sh"
        run_sh.write_text(
            "#!/usr/bin/env bash\n"
            "# Chạy crawl riêng nguồn này; tham số truyền thẳng cho lệnh crawl.\n"
            "set -euo pipefail\n"
            "cd \"$(dirname \"$0\")/../..\"\n"
            f"exec python3 -m report_intel.cli crawl --source {source.id} \"$@\"\n",
            encoding="utf-8")
        run_sh.chmod(0o755)
        created.append(env_dir)
    rows = "\n".join(
        f"| `{s.id}` | {s.name} | {s.type} | {s.seed_status} | {s.access} | "
        f"{', '.join(s.categories)} |" for s in sources)
    (env_root / "README.md").write_text(f"""# Môi trường crawl theo nguồn

Mỗi nguồn một môi trường độc lập `environments/<id>/`: README riêng, `source.yaml`,
`run.bat`/`run.sh` chạy riêng nguồn, `state.sqlite` dedup riêng và metadata riêng.
Registry gốc: `config/sources.yaml`; sửa registry rồi chạy
`python -m report_intel.cli envs init` để tái tạo/sinh bổ sung (không xóa state cũ).

Nguyên tắc chung: chỉ tài liệu công khai, tôn trọng robots.txt + delay, dừng nguồn khi
429/403 dạng rate-limit, không vượt đăng nhập/paywall/CAPTCHA. Nguồn `candidate_seed`
chưa xác minh đường dẫn research: chạy `sources doctor` probe trước khi crawl sâu.

| id | Nguồn | Loại | Trạng thái seed | Access | Category |
|---|---|---|---|---|---|
{rows}

Lệnh tổng: `sources list`, `sources doctor [--source a,b]`,
`crawl --source a,b [--category company,industry] [--tickers DHC,BCM] [--dry-run]`,
`crawl-all` (mọi nguồn enabled, tuần tự, nguồn lỗi không dừng nguồn khác).
""", encoding="utf-8")
    log(f"Đã sinh {len(created)} môi trường tại {env_root}")
    return created
