# Môi trường crawl: Phú Hưng Securities (PHS) (`phs`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **candidate_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: phs.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://www.phs.vn/` (category: all)

Ghi chú: Seed trang chủ candidate, chưa xác minh đường dẫn research; discovery tự tìm trang listing, doctor probe trước khi crawl sâu.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source phs
python -m report_intel.cli crawl --source phs --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source phs --tickers DHC,BCM --max-reports 20
# hoặc: environments/phs/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/phs/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/phs/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/phs/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
