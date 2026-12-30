# Quy trình từ mã cần phân tích đến báo cáo

## 1. Chọn mã và câu hỏi

Điền `config/watchlist.yaml`. Mỗi mã cần một câu hỏi đầu tư đủ sắc để brief và
báo cáo có trục: biến số nào quyết định, ngưỡng nào làm luận điểm đổi chiều.

## 2. Tải báo cáo

```bash
python -m report_intel.cli download --tickers DHC,BCM
```

- CafeF và Vietstock chạy song song, lưu chung `data/reports/YYYY/TICKER/`.
- Chỉ tải mã trong watchlist; mã nhận diện từ tiêu đề/mô tả và trang chi tiết.
  Khi nghi ngờ nhận diện sai, thêm `--strict-ticker-scan`.
- **Dữ liệu đã có thì sử dụng lại, không tải mới:** trước khi quét nguồn,
  hệ thống kiểm kê kho `data/reports/` + record đã trích xuất trong
  `knowledge/` (khử trùng sha256). Mã đã đủ `--max-per-ticker` thì bỏ qua
  hẳn bước tải; mã còn thiếu chỉ tải bổ sung phần thiếu. Chỉ khi thêm
  `--refresh` mới quét lại để tìm báo cáo mới hơn, và khi đó báo cáo đã
  biết vẫn bị bỏ qua qua cache/file, chỉ báo cáo chưa từng có mới tải.
- Cache SQLite giúp lần sau chỉ tải báo cáo mới. Tự dừng khi cache mỗi nguồn
  đạt 50 (`--cache-stop`) hoặc mọi mã đủ `--max-per-ticker` báo cáo.
- Nút tải dùng JS thì bật `--selenium` (cần Chrome + requirements-optional).

## 3. Trích xuất

```bash
python -m report_intel.cli extract --tickers DHC,BCM
```

File nguồn không đổi thì dùng lại JSON + text đã trích xuất (đối chiếu
`source_sha256`), không đọc lại PDF; chỉ file mới/file đã đổi mới trích
xuất, `--force` mới làm lại toàn bộ. Mỗi báo cáo thành một JSON trong
`knowledge/<MÃ>/reports/` gồm khuyến nghị,
giá mục tiêu, thị giá, upside ghi nhận và upside tự tính, dòng dự phóng theo
chỉ tiêu, tín hiệu động lực/rủi ro, cấu trúc mục lục và danh sách thiếu dữ
kiện. Text toàn văn ở `data/text/<MÃ>/` (không commit). PDF scan ít text sẽ
được cảnh báo cần OCR.

## 4. Học giọng văn

```bash
python -m report_intel.cli learn-voice --tickers DHC,BCM
```

Sinh `VOICE_PROFILE.md` theo mã và `VOICE_PROFILE_TONG.md` toàn watchlist:
độ dài câu, mật độ số, từ nối nhân quả, mức khẳng định/phòng thủ, trình tự
cấu trúc, khung câu trừu tượng. Phương pháp chi tiết ở `docs/VOICE_LEARNING.md`.

## 5. Brief và viết báo cáo

```bash
python -m report_intel.cli brief --tickers DHC,BCM
```

`BRIEF.md` gom khoảng giá mục tiêu tham chiếu, khuyến nghị ghi nhận, chủ đề
lặp lại, dòng dự phóng đối soát và thiếu dữ kiện. Từ brief, viết báo cáo nhà
theo chuẩn trình bày trong repo
[PHANTICH_COPHIEU_OK](https://github.com/lephuonghai107/PHANTICH_COPHIEU_OK)
(chuẩn chung + `docs/ma-co-phieu/<MÃ>.md`), dùng prompt trong `prompts/`.
Phía PHANTICH_COPHIEU_OK lấy gói đầu vào bằng
`scripts/lay_thong_tin_co_phieu.py <MÃ> --pipeline`.

## 6. Cập nhật định kỳ

Chạy lại pipeline mỗi tuần hoặc khi có kết quả quý/sự kiện mới, thêm
`--refresh` khi muốn kiểm tra báo cáo mới hơn. Kho đã có được sử dụng lại
toàn bộ (file, record, text, cache); chỉ phần còn thiếu/chưa từng có mới
tải và trích xuất. Brief và hồ sơ giọng văn được sinh lại từ toàn bộ kho.
Kiểm tra dòng cảnh báo độ mới trong brief trước khi dùng lại kết luận cũ.
