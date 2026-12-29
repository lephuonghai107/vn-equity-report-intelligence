# knowledge/

Đầu ra sinh tự động theo từng mã:

- `<MÃ>/BRIEF.md` — brief phân tích
- `<MÃ>/VOICE_PROFILE.md` — hồ sơ giọng văn của mã
- `<MÃ>/voice_metrics.json` — chỉ số giọng văn dạng máy đọc
- `<MÃ>/reports/*.json` — trích xuất từng báo cáo (không commit mặc định)
- `VOICE_PROFILE_TONG.md` — hồ sơ giọng văn toàn watchlist
- `index.csv` / `index.json` — chỉ mục toàn kho

Chạy `python -m report_intel.cli pipeline --tickers <MÃ>` để sinh các file này.
