# Môi trường crawl: Mirae Asset (`mirae_asset`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **candidate_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: masvn.com
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://masvn.com/` (category: all)

Ghi chú: Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source mirae_asset
python -m report_intel.cli crawl --source mirae_asset --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source mirae_asset --tickers DHC,BCM --max-reports 20
# hoặc: environments/mirae_asset/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/mirae_asset/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/mirae_asset/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/mirae_asset/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
