# Môi trường crawl: TCBS (`tcbs`)

- Loại nguồn: broker | adapter: generic_html | access: login_maybe
- Trạng thái seed: **verified_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: tcbs.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://www.tcbs.com.vn/` (category: all)

Ghi chú: Có trang 'Báo cáo phân tích' công khai, PDF ở wp-content/uploads/YYYY/MM/; phần TCAnalysis cần tài khoản (login_maybe) — chỉ crawl phần công khai, không vượt đăng nhập.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source tcbs
python -m report_intel.cli crawl --source tcbs --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source tcbs --tickers DHC,BCM --max-reports 20
# hoặc: environments/tcbs/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/tcbs/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/tcbs/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/tcbs/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
