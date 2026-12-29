# Môi trường crawl: CafeF (`cafef`)

- Loại nguồn: aggregator | adapter: legacy_core | access: public
- Trạng thái seed: **legacy_core** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: cafef.vn
- Delay mặc định: 1.0s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

> Nguồn này dùng lõi cũ: lệnh `download` (CafeF/Vietstock song song, Selenium fallback) vẫn là đường chính cho báo cáo theo mã; `crawl` generic chỉ bổ sung phân loại ngành/thị trường.

## Seed

- `https://cafef.vn/du-lieu/phan-tich-bao-cao/cap-nhat-doanh-nghiep-khuyen-nghi.chn` (category: company)
- `https://cafef.vn/du-lieu/phan-tich-bao-cao.chn` (category: industry)

Ghi chú: Lõi cũ (download) là đường chính cho báo cáo doanh nghiệp theo mã; seed ngành bổ sung cho crawl đa nguồn. Không đổi hành vi lõi cũ.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source cafef
python -m report_intel.cli crawl --source cafef --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source cafef --tickers DHC,BCM --max-reports 20
# hoặc: environments/cafef/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/cafef/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/cafef/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/cafef/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
