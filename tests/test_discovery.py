from report_intel.discovery import cafef_pdf_urls, normalize_item, vietstock_id


def test_vietstock_id_from_url_and_bare():
    assert vietstock_id("https://finance.vietstock.vn/bao-cao-phan-tich/23328/x") == "23328"
    assert vietstock_id(23228) == "23228"


def test_cafef_pdf_urls_prefers_mediacdn_phantich():
    raw = (b'<a href="https://example.com/a.pdf">x</a>'
           b'<a href="https://mediacdn.vn/PhanTichBaoCao/b.pdf">y</a>')
    assert cafef_pdf_urls(raw)[0].endswith("PhanTichBaoCao/b.pdf")


def test_normalize_item_defaults_and_kind_validation():
    e = normalize_item({"source": "vietstock", "id": 1}, "ticker", "MWG")
    assert e["ticker"] == "MWG" and e["access_level"] == "seen_not_retrieved"
    try:
        normalize_item({"kind": "sai"}, "ticker", "MWG")
        assert False
    except ValueError:
        pass
