# Môi trường crawl: Vietstock (`vietstock`)

- Loại nguồn: aggregator | adapter: legacy_core | access: public
- Trạng thái seed: **legacy_core** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: finance.vietstock.vn, vietstock.vn
- Delay mặc định: 1.0s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

> Nguồn này dùng lõi cũ: lệnh `download` (CafeF/Vietstock song song, Selenium fallback) vẫn là đường chính cho báo cáo theo mã; `crawl` generic chỉ bổ sung phân loại ngành/thị trường.

## Seed

- `https://finance.vietstock.vn/bao-cao-phan-tich/phan-tich-doanh-nghiep` (category: company)

Ghi chú: Lõi cũ (download) là đường chính; crawl đa nguồn dùng cùng seed để lấy thêm phân loại ngành/thị trường nếu trang có liên kết.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source vietstock
python -m report_intel.cli crawl --source vietstock --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source vietstock --tickers DHC,BCM --max-reports 20
# hoặc: environments/vietstock/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/vietstock/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/vietstock/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/vietstock/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
