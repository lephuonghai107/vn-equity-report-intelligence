# Môi trường crawl: Vietcap (`vietcap`)

- Loại nguồn: broker | adapter: generic_html | access: login_maybe
- Trạng thái seed: **verified_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: iq.vietcap.com.vn, trading.vietcap.com.vn, vietcap.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://iq.vietcap.com.vn/coverage` (category: company)
- `https://trading.vietcap.com.vn/iq/report-detail/vi/` (category: company)

Ghi chú: Vietcap IQ có thể yêu cầu đăng nhập: chỉ crawl phần công khai, tuyệt đối không vượt đăng nhập. Doctor sẽ cho biết phần nào mở công khai.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source vietcap
python -m report_intel.cli crawl --source vietcap --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source vietcap --tickers DHC,BCM --max-reports 20
# hoặc: environments/vietcap/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/vietcap/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/vietcap/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/vietcap/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
