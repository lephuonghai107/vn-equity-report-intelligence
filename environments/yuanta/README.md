# Môi trường crawl: Yuanta Việt Nam (`yuanta`)

- Loại nguồn: broker | adapter: generic_html | access: public
- Trạng thái seed: **candidate_seed** (legacy_core = lõi cũ; verified_seed = đã kiểm chứng;
  candidate_seed = mới có trang chủ, chưa xác minh đường dẫn research — chạy doctor probe trước)
- Loại báo cáo hướng tới: company, industry, market, strategy, macro (+ technical/other khi phân loại)
- allowed_domains: yuanta.com.vn
- Delay mặc định: 1.5s/request. Chỉ công khai, tôn trọng robots.txt,
  dừng khi 429/403 rate-limit, không vượt đăng nhập/paywall/CAPTCHA.

## Seed

- `https://yuanta.com.vn/` (category: all)

Ghi chú: Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl.

## Chạy riêng nguồn này

```bash
python -m report_intel.cli sources doctor --source yuanta
python -m report_intel.cli crawl --source yuanta --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source yuanta --tickers DHC,BCM --max-reports 20
# hoặc: environments/yuanta/run.sh --tickers DHC,BCM  (Windows: run.bat --tickers DHC,BCM)
```

## Dữ liệu / cache của môi trường

- File tải về: `data/reports/yuanta/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
  (không commit git).
- Dedup + lịch sử: `environments/yuanta/state.sqlite` (không commit).
- Metadata xuất mỗi lần chạy: `environments/yuanta/metadata.csv` / `metadata.json`
  (không commit; `extract` đọc để gắn source_internal/category/sector).
- Cấu hình nguồn: `source.yaml` trong thư mục này (bản sao từ `config/sources.yaml`;
  sửa registry gốc rồi chạy `envs init` để đồng bộ lại).
