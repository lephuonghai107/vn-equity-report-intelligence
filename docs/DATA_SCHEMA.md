# Schema dữ liệu trích xuất

Mỗi báo cáo một file `knowledge/<MÃ>/reports/<tên-file>.json`:

| Trường | Ý nghĩa |
|---|---|
| `ticker`, `title`, `report_date` | Mã, tiêu đề, ngày báo cáo (từ metadata tải) |
| `source_internal` | Nguồn gốc nội bộ để truy vết; không đưa lên slide |
| `downloaded_from`, `report_url`, `local_file` | Nơi tải, link gốc, file trên máy |
| `pages`, `read_method`, `read_warnings` | Cách đọc và cảnh báo (scan, thiếu thư viện) |
| `rating` | Khuyến nghị đọc được, trống nếu không đọc được |
| `target_price_vnd`, `current_price_vnd` | Giá mục tiêu và thị giá, quy về đồng/cp |
| `upside_stated_pct` | Upside báo cáo tự ghi |
| `upside_computed_pct` | Upside tự tính từ hai giá trên, để đối soát |
| `forecast_lines` | Dòng bảng dự phóng theo chỉ tiêu, giữ nguyên dòng gốc + số + năm |
| `driver_signals`, `risk_signals` | Câu tín hiệu động lực/rủi ro, trích ngắn để đối soát nội bộ |
| `headings`, `sections_present` | Mục lục bắt được và phần nào có mặt |
| `data_gaps` | Thiếu dữ kiện cần bổ sung, không tự lấp |

Quy ước số: giá dưới 1.000 được hiểu là nghìn đồng/cp và nhân 1.000; số kiểu
Việt Nam `36.000` và `1.234,5` đều đọc được. Mọi trường trống đều có lý do
trong `data_gaps` hoặc `read_warnings`.

`knowledge/index.csv` / `index.json` là chỉ mục phẳng toàn kho để lọc nhanh
theo mã, ngày, khuyến nghị, giá mục tiêu.
