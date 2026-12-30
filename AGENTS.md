# AGENTS.md — quy tắc làm việc với repo này

Repo này là **đầu vào** của quy trình phân tích: tải báo cáo theo mã, trích
xuất dữ liệu, học giọng văn, tạo brief. Chuẩn trình bày báo cáo cổ phiếu đầu
ra nằm ở repo [lephuonghai107/PHANTICH_COPHIEU_OK](https://github.com/lephuonghai107/PHANTICH_COPHIEU_OK)
(chuẩn chung `docs/CHUAN_CHUNG.md` + `docs/ma-co-phieu/<MÃ>.md` theo từng mã,
checklist `templates/CHECKLIST_BAO_CAO.md`). Hai repo đã tích hợp hai chiều
(chốt 29/12/2026): phía PHANTICH_COPHIEU_OK có `AGENTS.md` +
`docs/TICH_HOP_DU_LIEU_GIONG_VAN.md` + `intelligence/source.json` trỏ về repo
này, và script `scripts/lay_thong_tin_co_phieu.py <MÃ> --pipeline` tự lấy gói
brief/dữ liệu/giọng văn từ đây trước khi phân tích. Phân tích ngành dùng repo
chuẩn ngành riêng `lephuonghai107/PHANTICH_NGANH_OK`. Các repo bổ trợ nhau,
không trộn lẫn vai trò: repo này không chứa chuẩn trình bày, repo chuẩn
không chứa dữ liệu trích xuất.

## Khi được giao một mã cần phân tích

1. Thêm mã vào `config/watchlist.yaml` kèm câu hỏi đầu tư, hoặc chạy
   `python -m report_intel.cli pipeline --tickers <MÃ>`. Nếu yêu cầu đến từ
   phía PHANTICH_COPHIEU_OK, đường chuẩn là script tích hợp ở repo đó
   (`scripts/lay_thong_tin_co_phieu.py <MÃ> --pipeline`) — nó gọi pipeline
   của repo này khi mã còn thiếu brief/giọng/dữ liệu.
2. Đọc `knowledge/<MÃ>/BRIEF.md` và `knowledge/<MÃ>/VOICE_PROFILE.md` trước
   khi viết. Brief cho biết khoảng tham chiếu, chủ đề lặp lại và thiếu dữ kiện.
3. Thiếu dữ kiện trong brief phải được bổ sung từ nguồn gốc (báo cáo tài
   chính, công bố thông tin, mô hình nhà) — không lấp bằng suy đoán.
4. Viết theo giọng đã học: kết luận có số ở đầu, chuỗi hiện tượng → nguyên
   nhân → số liệu → hệ quả → ngưỡng theo dõi, YoY kèm mọi dự phóng, rủi ro ở
   phần riêng với ngưỡng kích hoạt cụ thể.
5. **Bắt buộc (chốt 29/12/2026):** Phần phân tích trình bày thành đoạn văn phân tích chuyên sâu có cơ sở, không sáo rỗng, insights lồng ghép tự nhiên trong nội dung — không ghi từ “insights” hay nhãn tương tự vào sản phẩm. Áp dụng cho tất cả các slide, từ trang bìa đến trang khuyến cáo (disclaimer). Mỗi đoạn phải có cơ sở số liệu và chuỗi nhân quả kiểm chứng được; câu nào không gắn được với số liệu, cơ chế hoặc ngưỡng theo dõi thì cắt.

## Ưu tiên sử dụng lại dữ liệu đã có (bắt buộc, chốt 30/12/2026)

- **Dữ liệu báo cáo đã có thì sử dụng lại, không tải mới.** Trước bất kỳ
  lần quét/tải nào, kiểm kê kho hiện có: file hợp lệ trong `data/reports/`
  (khử trùng sha256, loại file giả định dạng) cộng record đã trích xuất
  trong `knowledge/<MÃ>/reports/` và text trong `data/text/`.
- Đủ `--max-per-ticker` cho một mã thì **không quét nguồn cho mã đó nữa**;
  thiếu mã nào chỉ tải bổ sung mã đó, chỉ phần còn thiếu. `pipeline` và
  `download` mặc định đã làm vậy; tầng CTCK cũng chỉ bổ sung phần thiếu.
- Chỉ khi người dùng chủ động yêu cầu kiểm tra báo cáo mới hơn mới dùng
  `--refresh` (quét lại listing); ngay cả khi refresh, báo cáo đã biết
  (cache theo report_url, file đã có, cùng file_url ở môi trường nguồn
  khác, manifest/file của discovery bundle) vẫn bị bỏ qua, không tải lại.
  Chỉ báo cáo chưa từng có mới được tải.
- `extract` dùng lại JSON + text đã có khi file nguồn không đổi (khớp
  `source_sha256`); chỉ file mới/file đã đổi mới trích xuất lại,
  `--force`/`--force-extract` mới làm lại toàn bộ. Chỉ mục
  `knowledge/index.*` gom từ toàn bộ record đã có, chạy một mã không xóa
  chỉ mục mã khác.
- State ghi đã tải nhưng file không còn/không hợp lệ thì không tính là đã
  có: tải lại đúng file đó. Ngược lại file hợp lệ đã nằm trong kho thì
  tính là đã có kể cả khi state/cache bị mất.
- GitHub Actions khôi phục kho qua `actions/cache` giữa các lần chạy
  (không commit PDF/text vào git); lần chạy theo lịch dùng `--refresh`
  để phát hiện báo cáo mới nhưng vẫn bỏ qua báo cáo đã có trong cache.

## Ranh giới không được vượt

- Không sao chép nguyên văn đoạn văn, tiêu đề hay cấu trúc độc quyền của báo
  cáo nguồn. Học cách viết, viết lại bằng số liệu của mình.
- Không lấy giá mục tiêu/khuyến nghị của nguồn làm quan điểm nhà. Khoảng tham
  chiếu trong brief chỉ để đối soát và giải thích độ lệch của định giá nhà.
- Không nêu tên công ty chứng khoán nguồn trên slide/báo cáo xuất bản.
  `source_internal` trong JSON chỉ để truy vết nội bộ.
- Không commit file PDF/DOCX báo cáo của bên thứ ba hay text toàn văn vào
  git; chúng nằm trong `data/` đã bị `.gitignore`.
- Không bịa số. Trường trích xuất trống nghĩa là chưa đọc được: ghi rõ thiếu
  dữ kiện, đề xuất cách lấy, không tự điền.
- Phân biệt thực tế / dự phóng / giả định / chưa kiểm chứng trong mọi đầu ra.
- Chỉ tải tài liệu công khai với delay hợp lý; không vượt CAPTCHA, đăng nhập,
  paywall hay cơ chế chống truy cập. Gặp giới hạn tốc độ thì dừng nguồn đó.

## Đa nguồn (v2)

- Registry nguồn ở `config/sources.yaml`, mỗi nguồn một môi trường
  `environments/<id>/` (sinh bằng `envs init`, không sửa tay file sinh ra —
  sửa registry rồi sinh lại). Bảng nguồn + trạng thái xác minh: `docs/SOURCES.md`.
- `legacy_core` (CafeF/Vietstock): lệnh `download` là đường chính, không đổi
  hành vi. `verified_seed`: đã kiểm chứng đường dẫn. `candidate_seed`: mới có
  trang chủ, chưa xác minh research — không bịa URL sâu, để discovery tìm và
  `sources doctor` probe; xác minh được thì nâng trạng thái trong registry.
- `login_maybe` (Vietcap IQ, TCAnalysis): chỉ crawl phần công khai. Mọi nguồn:
  tôn trọng robots.txt, delay theo registry, dừng khi 429/403 rate-limit,
  giới hạn max-pages/max-reports; crawl hàng loạt phải có chỉ đạo rõ ràng,
  mặc định dry-run/doctor trước.
- File + state + metadata từng môi trường không commit; `source_internal`
  vẫn chỉ truy vết nội bộ, không nêu tên CTCK nguồn trên báo cáo xuất bản.
- Pipeline gồm tầng crawl CTCK theo mã (`cmd_broker_crawl`): CafeF/Vietstock
  xong, mã còn thiếu so với `--max-per-ticker` (đếm khử trùng sha256) mới
  quét CTCK, mặc định `verified_seed`, `--broker-sources all` mới quét mọi
  CTCK enabled; dừng khi đủ, nguồn lỗi không dừng pipeline.
- Discovery bundle (bổ sung 29/12/2026 từ repo BAO-CAO-DOANH-NGHIEP_LONG,
  chi tiết `docs/CRAWL_SUPPLEMENT.md`): ID/URL do agent/trình duyệt phát hiện
  nạp qua `bundle --input discovery.json`, manifest ghi mức truy cập trung
  thực, khử trùng sha256, ngày gốc khác ngày đăng lại. Vietstock
  `GET /downloadedoc/{id}` (HEAD 404), endpoint tìm kiếm trả rỗng; CafeF chỉ
  tải PDF mediacdn thật trong HTML, không đoán URL; Vietcap proxy trả HTML
  thì ghi chưa lấy được. Lớp số liệu Vietcap IQ/CafeF BCTC trong tài liệu
  bổ sung, chưa tích hợp code.

## Bảo trì lõi tải

- `legacy/report_downloader_tkinter.py` là bản gốc của người dùng, giữ nguyên.
  Sửa cơ chế tải thì sửa đồng bộ `src/report_intel/downloader_core.py` và ghi
  rõ khác biệt; không lặng lẽ đổi hành vi đã chạy tốt trên máy người dùng.
- Sau mỗi lần sửa code: chạy `python -m report_intel.cli self-test` và
  `python -W error::SyntaxWarning -m py_compile` trên file đã sửa.
- Kiểm thử offline không chứng minh được CafeF/Vietstock đang mở; khi báo cáo
  kết quả phải nói rõ phần nào đã chạy thật, phần nào mới kiểm thử mẫu.
