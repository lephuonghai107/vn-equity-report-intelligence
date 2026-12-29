# Môi trường crawl: MBS (`mbs`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **candidate_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: mbs.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://www.mbs.com.vn/` (category: all)

Ghi chú: Đã thấy PDF công khai dạng mbs.com.vn/files/uploads/YYYY/MM/*.pdf nhưng chưa xác minh đường dẫn trang research/listing; seed trang chủ + discovery (sitemap/link từ khóa) để tự tìm, cần doctor/probe xác nhận.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source mbs
python -m report_intel.cli crawl --source mbs --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source mbs --tickers DHC,BCM --max-reports 20
# hoặc: environments/mbs/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/mbs/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/mbs/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/mbs/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
