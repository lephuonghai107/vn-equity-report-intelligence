# Môi trường crawl: SSI (`ssi`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **verified_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: ssi.com.vn, ftp2.ssi.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://www.ssi.com.vn/khach-hang-ca-nhan/bao-cao-cong-ty` (category: company)

Ghi chú: Trang báo cáo công ty công khai; file PDF nằm trên ftp2.ssi.com.vn (Analyst_Report/Company_Note và Sector Report) nên domain này nằm trong allowed_domains.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source ssi
python -m report_intel.cli crawl --source ssi --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source ssi --tickers DHC,BCM --max-reports 20
# hoặc: environments/ssi/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/ssi/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/ssi/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/ssi/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
