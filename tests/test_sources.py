# -*- coding: utf-8 -*-
"""Kiểm thử offline đa nguồn: không mạng thật, session giả lập."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from report_intel import sources as S

ROOT = Path(__file__).resolve().parents[1]


def test_registry_valid():
    sources = S.load_sources()
    assert len(sources) >= 28
    ids = [s.id for s in sources]
    assert len(ids) == len(set(ids)), "id nguồn phải duy nhất"
    for s in sources:
        assert s.seeds, s.id
        assert all(seed.url.startswith("https://") for seed in s.seeds), s.id
        assert s.allowed_domains, s.id
        assert s.seed_status in ("legacy_core", "verified_seed", "candidate_seed")
        assert (ROOT / "environments" / s.id / "README.md").exists(), \
            f"thiếu môi trường cho {s.id}: chạy envs init"
    by_id = {s.id: s for s in sources}
    assert by_id["cafef"].adapter == "legacy_core"
    assert by_id["vietcap"].access == "login_maybe"
    assert "ftp2.ssi.com.vn" in by_id["ssi"].allowed_domains


def test_sectors_valid():
    sectors = S.load_sectors()
    assert len(sectors) == 20
    assert S.resolve_sector_ids(["ban-le"], sectors) == ["ban-le-tieu-dung"]
    assert S.resolve_sector_ids(["ngan-hang"], sectors) == ["ngan-hang"]


def test_classify_category():
    assert S.classify_category("Báo cáo ngành ngân hàng 2027") == "industry"
    assert S.classify_category("Sector update: steel") == "industry"
    assert S.classify_category("Chiến lược đầu tư 2027 - Outlook") == "strategy"
    assert S.classify_category("Báo cáo vĩ mô tháng 12: lạm phát hạ nhiệt") == "macro"
    assert S.classify_category("Market daily: VN-Index tăng điểm") == "market"
    assert S.classify_category("Phân tích kỹ thuật VN-Index") == "technical"
    assert S.classify_category("DHC - Cập nhật doanh nghiệp, khuyến nghị Mua") == "company"
    assert S.classify_category("Tin tức chung") == "other"


def test_detect_ticker_and_date():
    assert S.detect_ticker("BCM - Báo cáo cập nhật") == "BCM"
    assert S.detect_ticker("Báo cáo ngành thép") == ""
    assert S.parse_report_date("Báo cáo 29/12/2026") == "2026-12-29"
    assert S.parse_report_date("", "https://x.vn/wp-content/uploads/2026/12/a.pdf") == "2026-12"
    assert S.parse_report_date("không ngày") == ""


def test_extract_links():
    html = """
    <html><head><title>Báo cáo phân tích</title></head><body>
    <a href="/files/DHC-cap-nhat.pdf">DHC - Cập nhật doanh nghiệp</a>
    <a href="https://cdn.example.com/bao-cao-nganh-thep.pdf">Báo cáo ngành thép</a>
    <a href="/nghien-cuu/bao-cao-nganh-ngan-hang">Báo cáo ngành ngân hàng</a>
    <a href="/dang-nhap">Đăng nhập</a>
    <a href="/tuyen-dung">Tuyển dụng</a>
    <a href="/gioi-thieu">Giới thiệu</a>
    <a href="mailto:a@b.vn">Email</a>
    </body></html>"""
    files, details = S.extract_links(html, "https://broker.vn/bao-cao")
    file_urls = [u for u, _ in files]
    assert "https://broker.vn/files/DHC-cap-nhat.pdf" in file_urls
    assert "https://cdn.example.com/bao-cao-nganh-thep.pdf" in file_urls
    detail_urls = [u for u, _ in details]
    assert detail_urls == ["https://broker.vn/nghien-cuu/bao-cao-nganh-ngan-hang"]


def test_robots_parse():
    rules = S.RobotsRules(
        "User-agent: *\nDisallow: /private/\nAllow: /private/public/\n\n"
        "User-agent: googlebot\nDisallow: /\n")
    assert not rules.can_fetch("https://x.vn/private/report.pdf")
    assert rules.can_fetch("https://x.vn/private/public/report.pdf")
    assert rules.can_fetch("https://x.vn/bao-cao")
    bot_rules = S.RobotsRules(
        f"User-agent: {S.BOT_NAME}\nDisallow: /research/\n\nUser-agent: *\nDisallow: /admin/\n")
    assert not bot_rules.can_fetch("https://x.vn/research/a")
    assert not bot_rules.can_fetch("https://x.vn/admin/a")
    assert bot_rules.can_fetch("https://x.vn/bao-cao")


def test_candidate_filters():
    sectors = S.load_sectors()
    cand = S._make_candidate(
        S.Source(id="ssi", name="SSI"), "Báo cáo ngành ngân hàng 2027",
        "https://ssi.example/bao-cao-nganh", "", "all", sectors)
    assert cand.category == "industry" and cand.sector == "ngan-hang"
    assert S.candidate_matches(cand, S.CrawlFilters(sectors=["ngan-hang"]))
    assert not S.candidate_matches(cand, S.CrawlFilters(sectors=["ban-le-tieu-dung"]))
    assert not S.candidate_matches(cand, S.CrawlFilters(tickers=["DHC"]))
    dhc = S._make_candidate(S.Source(id="ssi", name="SSI"), "DHC cập nhật",
                            "", "https://x.vn/DHC.pdf", "all", sectors)
    assert S.candidate_matches(dhc, S.CrawlFilters(tickers=["DHC"]))
    assert not S.candidate_matches(dhc, S.CrawlFilters(tickers=["BCM"]))
    assert S.candidate_matches(dhc, S.CrawlFilters(keywords=["cập nhật"]))


class FakeResp:
    def __init__(self, status=200, text="", content=b"", ctype="text/html", url=""):
        self.status_code = status
        self.text = text
        self.content = content or text.encode("utf-8")
        self.headers = {"Content-Type": ctype}
        self.url = url


class FakeSession:
    """Site giả: listing -> chi tiết -> PDF; robots cho phép; sitemap/wp-json 404."""

    def __init__(self):
        self.calls = []

    def get(self, url, headers=None, timeout=None, stream=False):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return FakeResp(text="User-agent: *\nDisallow: /admin/\n", url=url)
        if url == "https://broker.example/bao-cao":
            return FakeResp(text=(
                '<a href="/chi-tiet/DHC-cap-nhat">DHC - Cập nhật doanh nghiệp</a>'
                '<a href="/files/bao-cao-nganh-thep.pdf">Báo cáo ngành thép 2027</a>'), url=url)
        if url == "https://broker.example/chi-tiet/DHC-cap-nhat":
            return FakeResp(text=(
                "<title>DHC - Cập nhật doanh nghiệp</title>"
                '<a href="/files/DHC-2026-12-29.pdf">Tải báo cáo DHC</a>'), url=url)
        if url.endswith(".pdf"):
            return FakeResp(content=b"%PDF-1.7 fake", ctype="application/pdf", url=url)
        return FakeResp(status=404, text="not found", url=url)


def _fake_source():
    return S.Source(id="fakebroker", name="Fake", seeds=[S.Seed("https://broker.example/bao-cao", "company")],
                    allowed_domains=["broker.example"], delay_seconds=0)


def test_crawl_and_dedup_sqlite(tmp_path):
    session = FakeSession()
    summary = S.crawl_source(_fake_source(), root=tmp_path, max_reports=10, max_pages=5,
                             delay=0, session=session, log=lambda *_: None)
    assert summary["downloaded"] == 2, summary
    saved = sorted((tmp_path / "data/reports/fakebroker").rglob("*.pdf"))
    assert len(saved) == 2
    assert any("/company/DHC/" in str(p) for p in saved)
    assert any("/industry/thep-vat-lieu/" in str(p) for p in saved)
    assert (tmp_path / "environments/fakebroker/metadata.json").exists()
    # Chạy lại: dedup SQLite chặn tải trùng.
    again = S.crawl_source(_fake_source(), root=tmp_path, max_reports=10, max_pages=5,
                           delay=0, session=FakeSession(), log=lambda *_: None)
    assert again["downloaded"] == 0 and again["skipped_cached"] == 2, again


def test_crawl_dry_run_and_filter(tmp_path):
    summary = S.crawl_source(_fake_source(), S.CrawlFilters(tickers=["DHC"]),
                             root=tmp_path, max_reports=10, max_pages=5, dry_run=True,
                             delay=0, session=FakeSession(), log=lambda *_: None)
    assert summary["downloaded"] == 0
    assert all(i["status"] in ("dry_run", "detail_only") for i in summary["items"])
    assert not list((tmp_path / "data").rglob("*.pdf")) if (tmp_path / "data").exists() else True


def test_doctor_offline():
    results = S.doctor_source(_fake_source(), delay=0, session=FakeSession(),
                              log=lambda *_: None)
    assert len(results) == 1
    r = results[0]
    assert r.status_code == 200 and r.file_links == 1 and r.detail_links == 1
    assert r.robots_allowed is True


def test_magic_and_pagination():
    assert S.magic_ok(".pdf", b"%PDF-1.7")
    assert not S.magic_ok(".pdf", b"<html>")
    assert S.magic_ok(".xlsx", b"PK\x03\x04")
    urls = S.generate_pagination_urls("https://x.vn/bao-cao", 3)
    assert "https://x.vn/bao-cao?page=2" in urls
    assert "https://x.vn/bao-cao/page/2" in urls
    assert "https://x.vn/bao-cao/trang-2" in urls


def test_extract_links_bo_dieu_huong_du_lieu():
    html = """
    <a href="/nganh/60-bat-dong-san.htm">Bất động sản - chi tiết ngành</a>
    <a href="/tai-lieu/bao-cao-tai-chinh.htm">Báo cáo tài chính</a>
    <a href="/bao-cao-phan-tich/123/dhc-cap-nhat.htm">DHC: Báo cáo cập nhật doanh nghiệp</a>
    """
    files, details = S.extract_links(html, "https://finance.vietstock.vn/bao-cao-phan-tich")
    urls = [u for u, _ in details]
    assert any("dhc-cap-nhat" in u for u in urls)
    assert not any("/nganh/" in u or "bao-cao-tai-chinh" in u for u in urls)
