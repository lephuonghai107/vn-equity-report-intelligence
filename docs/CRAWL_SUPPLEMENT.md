# Bổ sung cách crawl từ repo BAO-CAO-DOANH-NGHIEP_LONG

Tham khảo `lephuonghai107/BAO-CAO-DOANH-NGHIEP_LONG`,
`shared/moi-truong-cao-bao-cao/` (`collect.py`, `reports.py`), kiểm chứng thật
29/12/2026. Repo đó là chuẩn báo cáo doanh nghiệp; phần dùng được cho repo này
là môi trường cào hai lớp. Đã tích hợp vào `src/report_intel/discovery.py` và
lệnh `bundle`; lớp số liệu ghi dưới đây để dùng khi cần đối chiếu BCTC.

## Lớp tài liệu (đã tích hợp: lệnh `bundle`)

Quy trình: agent/trình duyệt phát hiện ID/URL thật → ghi discovery JSON →
`bundle` tải PDF, khử trùng sha256 cross-source, ghi `manifest.json`.

```bash
python -m report_intel.cli bundle --ticker MWG \
  --input discovery.json --out data/bundle/MWG
# discovery.json: [{"source":"vietstock","id":23328,"date":"2026-12-02",
#   "title":"...","kind":"company_analysis"},
#  {"source":"cafef","url":"https://cafef.vn/du-lieu/report/...chn"}]
```

- Vietstock: `GET /downloadedoc/{id}` trả PDF công khai, không đăng nhập;
  HEAD trả 404 nên luôn GET. Endpoint tìm kiếm `POST /View/ChannelEDocumentPage`
  trả rỗng dù giao diện có hàng trăm báo cáo — ID phải lấy từ href
  `/bao-cao-phan-tich/{id}/...`. ID không đơn điệu theo ngày.
- CafeF: HTML trang report có thể chứa URL PDF mediacdn `PhanTichBaoCao`;
  trích được thì tải, không thì ghi metadata/tóm tắt công khai
  (`public_summary`), không đoán URL. Link xem tất cả theo mã trả 404.
- Vietcap: PDF proxy tải bằng script trả HTML vỏ ứng dụng, không phải PDF;
  ghi `seen_not_retrieved`, cần trình duyệt/phiên hợp lệ, không lách.
- Manifest mỗi mục: nguồn, loại (`company_analysis|sector_analysis|
  financial_statement|annual_report|other`), mã/ngành, CTCK, **ngày gốc**
  (không phải ngày đăng lại), tiêu đề, URL, đường dẫn, số trang, `text_chars`,
  `scanned` (<300 ký tự/trang), `sha256`, `duplicate_of`, mức truy cập
  (`full_text|public_summary|seen_not_retrieved|locked`).
- Trùng bản giữa nguồn (cùng báo cáo ở Vietstock và CafeF) khử bằng sha256,
  không đếm hai lần thành hai bằng chứng.
- Giãn request ≥1,5 giây/host; 401/403/429 thì dừng host đó trong lần chạy,
  ghi `locked`; không vòng qua đăng nhập/paywall, không đổi User-Agent để qua mặt.

## Lớp số liệu (tham khảo `collect.py`, chưa tích hợp code)

- Vietcap IQ API công khai: `iq.vietcap.com.vn/api/iq-insight-service/v1/company/{mã}`
  cho hồ sơ/cổ đông; BCTC quý/năm ba báo cáo trả mã trường `isa*/bsa*/cfa*`
  không nhãn — bảng ánh xạ đã kiểm chứng bằng đồng nhất thức kế toán và đối
  chiếu nhãn CafeF (nợ vay: `bsa56` ngắn hạn, `bsa71` dài hạn; lãi liên kết có
  thể ở `isa102` khi `isa15` bằng 0; mẫu ngân hàng/chứng khoán/bảo hiểm khác
  mẫu doanh nghiệp, chỉ giữ raw).
- CafeF BCTC tóm tắt có nhãn: `apiweb.cafef.vn/api/v1/BCTC/GetReportSummary`
  để đối chiếu chéo và lấy kỳ cũ; giới thiệu/cùng ngành qua Ajax.
- Giá: Yahoo Finance chart API (mã `.VN`, kèm cổ tức/chia tách), VNDIRECT
  dchart cho VN-Index và dự phòng giá. SSI/TCBS từng 403, không lách.
- BCTC số liệu không thay BCTC gốc PDF/thuyết minh; số không lấy được để
  null + ghi gaps, không bịa, không nội suy.
