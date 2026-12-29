# Môi trường crawl: VNDIRECT (`vndirect`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **verified_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: vndirect.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://www.vndirect.com.vn/en/category/company-note` (category: company)
- `https://www.vndirect.com.vn/en/category/industry` (category: industry)

Ghi chú: Category company-note đã kiểm chứng; seed category industry là candidate chưa xác minh, doctor/probe sẽ xác nhận hoặc loại bỏ.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source vndirect
python -m report_intel.cli crawl --source vndirect --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source vndirect --tickers DHC,BCM --max-reports 20
# hoặc: environments/vndirect/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/vndirect/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/vndirect/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/vndirect/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
