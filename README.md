# VN Equity Report Intelligence

Hệ thống tự động **tải báo cáo phân tích theo mã cần phân tích**, **trích xuất
thông tin và dữ liệu**, **học giọng văn phân tích** từ chính các báo cáo đó, rồi
gom thành **brief theo từng mã** để viết báo cáo nhà.

Lõi tải kế thừa nguyên cơ chế của file Tkinter gốc
`4_report_downloader_2026_cafef_vietstock_parallel_AUTO_STOP_CACHE50.py`
(giữ nguyên trong `legacy/`): CafeF + Vietstock chạy song song, cache SQLite,
tự dừng khi cache mỗi nguồn đạt 50, chia thư mục `YYYY/TICKER`, kiểm tra magic
bytes để không lưu nhầm file HTML/icon, Selenium fallback khi nút tải dùng JS.

## Luồng hoạt động

```text
config/watchlist.yaml  (mã cần phân tích + câu hỏi đầu tư)
        │
        ▼  download    CafeF + Vietstock song song, chỉ lấy mã trong watchlist
data/reports/YYYY/TICKER/*.pdf        (+ metadata SQLite/CSV/Excel)
        │
        ▼  extract     đọc PDF/DOCX/XLSX, rút khuyến nghị, giá mục tiêu,
data/text/TICKER/*.txt                upside, dòng dự phóng, động lực, rủi ro
knowledge/TICKER/reports/*.json
        │
        ▼  learn-voice đo dấu vân tay phong cách, không sao chép câu chữ
knowledge/TICKER/VOICE_PROFILE.md
        │
        ▼  brief       khoảng tham chiếu, chủ đề lặp lại, thiếu dữ kiện
knowledge/TICKER/BRIEF.md  ──►  viết báo cáo theo chuẩn repo PHANTICH_COPHIEU_OK
```

Repo này là đầu vào; chuẩn trình bày báo cáo cổ phiếu đầu ra nằm ở
[PHANTICH_COPHIEU_OK](https://github.com/lephuonghai107/PHANTICH_COPHIEU_OK)
(đã tích hợp hai chiều: phía đó chạy
`scripts/lay_thong_tin_co_phieu.py <MÃ> --pipeline` để lấy brief/dữ liệu/giọng
văn từ repo này trước khi phân tích; xem `AGENTS.md`).

## Chạy nhanh

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
python -m report_intel.cli doctor
python -m report_intel.cli self-test
python -m report_intel.cli pipeline --tickers DHC,BCM
```

Trên Windows, nhấp đúp `scripts/run_pipeline.bat` (sửa danh sách mã trong file
hoặc điền `config/watchlist.yaml`). File này bật sẵn `--selenium` như bản
Tkinter gốc vì nút tải/phân trang của CafeF và Vietstock dùng JS; cần Chrome
trên máy. Chạy không Selenium vẫn đọc được listing nhưng một số file sẽ báo
`INVALID_DOWNLOAD`. Muốn dùng giao diện cũ:
`python legacy/report_downloader_tkinter.py`.

Chạy từng bước:

```bash
python -m report_intel.cli download --tickers DHC,BCM --max-per-ticker 20
python -m report_intel.cli broker-crawl --tickers DHC,BCM --max-per-ticker 20
python -m report_intel.cli extract --tickers DHC,BCM
python -m report_intel.cli learn-voice --tickers DHC,BCM
python -m report_intel.cli brief --tickers DHC,BCM
```

**Ưu tiên sử dụng lại dữ liệu đã có (mặc định):** trước khi chạm mạng,
`download`/`pipeline` kiểm kê kho `data/reports/` + record đã trích xuất
trong `knowledge/` (khử trùng sha256). Mã đã đủ `--max-per-ticker` thì bỏ
qua hẳn bước quét nguồn; mã còn thiếu chỉ tải bổ sung phần thiếu. Muốn
kiểm tra báo cáo mới hơn thì thêm `--refresh` — khi đó vẫn chỉ tải báo cáo
chưa từng có, báo cáo đã biết bị bỏ qua qua cache/file/manifest.
`extract` cũng dùng lại JSON + text đã có khi file nguồn không đổi
(`--force` mới trích xuất lại toàn bộ).

Tùy chọn tải quan trọng: `--lookback-days 365`, `--max-pages 200`,
`--cache-stop 50` (tự dừng theo cache), `--max-per-ticker 20` (đủ báo cáo/mã
thì dừng), `--refresh` (quét lại tìm báo cáo mới hơn), `--selenium` (click
phân trang thật, cần Chrome), `--strict-ticker-scan` (mở trang chi tiết mọi
báo cáo để xác nhận mã), `--all-tickers` (tải mọi mã như bản gốc).

Pipeline có thêm tầng crawl CTCK theo mã: sau CafeF/Vietstock, mã nào chưa
đủ `--max-per-ticker` báo cáo (đếm khử trùng sha256) sẽ được bổ sung từ các
CTCK trong registry, lọc đúng mã và category doanh nghiệp, dừng ngay khi đủ.
Mặc định `--broker-sources auto` chỉ quét CTCK `verified_seed` (SSI, Vietcap,
HSC, TCBS, VNDIRECT, VCBS); `--broker-sources all` quét mọi CTCK enabled,
`--broker-sources ssi,mbs` chọn nguồn cụ thể, `--no-brokers` tắt tầng này.
Giới hạn mỗi CTCK: `--broker-max-pages 12`, `--broker-max-per-source 20`.
Nguồn lỗi/rate-limit chỉ dừng nguồn đó, pipeline vẫn trích xuất phần đã có.

## Đa nguồn: CafeF, Vietstock, Vietcap, MBS, SSI, HSC, TCBS và các CTCK (v2)

Ngoài lõi CafeF/Vietstock theo mã, repo có registry **30 nguồn**
(`config/sources.yaml`): 2 aggregator (CafeF, Vietstock — `legacy_core`) và
28 công ty chứng khoán (SSI, Vietcap, MBS, HSC, TCBS, VNDIRECT, VCBS, PHS,
BSC, Rồng Việt, KIS, Mirae Asset, SHS, VPS, DNSE, FPTS, Agriseco, ABS, TVS,
DSC, VPBankS, LPBank Securities, Kafi, ACBS, Yuanta, VietinBank Securities,
Beta, Bảo Minh). Mỗi nguồn một môi trường độc lập `environments/<id>/`
(README, `source.yaml`, `run.bat`/`run.sh`, `state.sqlite` dedup riêng,
metadata riêng). Nguồn `verified_seed` đã kiểm chứng đường dẫn research;
nguồn `candidate_seed` mới có trang chủ — discovery (sitemap.xml, wp-json,
liên kết từ khóa báo cáo/phân tích/research) tự tìm trang listing và cần
`sources doctor` probe trước. Chi tiết từng nguồn: `docs/SOURCES.md`.

```bash
python -m report_intel.cli sources list [--type broker|aggregator]
python -m report_intel.cli sources doctor --source vietcap,ssi   # probe seed, không tải PDF
python -m report_intel.cli crawl --source vietcap,ssi,mbs --category company,industry --max-reports 20 --dry-run
python -m report_intel.cli crawl --source ssi,hsc --tickers DHC,BCM --max-reports 20
python -m report_intel.cli crawl --source tcbs,vndirect --sectors ngan-hang,ban-le --keywords "triển vọng"
python -m report_intel.cli crawl-all --category industry --max-reports 10 --max-pages 10
python -m report_intel.cli envs init   # sinh/tái tạo environments/<id>/ từ registry
python -m report_intel.cli envs list
# chạy riêng 1 môi trường: environments/ssi/run.sh --tickers DHC  (Windows: run.bat)
```

Crawl phân loại tự động company/industry/market/strategy/macro/technical,
gắn mã + ngành (20 ngành trong `config/sectors.yaml`), lưu file vào
`data/reports/<nguồn>/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`
(kiểm magic bytes như lõi cũ, dedup SQLite từng môi trường). `extract` đọc
`environments/*/metadata.json` để gắn `source_internal`/`category`/`sector`
vào record. Nguyên tắc: chỉ công khai, tôn trọng robots.txt + delay, dừng
nguồn khi 429/403 dạng rate-limit, không vượt đăng nhập/paywall/CAPTCHA
(Vietcap IQ, TCAnalysis là `login_maybe` — chỉ lấy phần công khai), PDF
không commit git.

## Thêm mã cần phân tích

Sửa `config/watchlist.yaml`: mỗi mã một mục gồm `ticker`, `priority`,
`question` (câu hỏi đầu tư), `max_reports`. Brief sẽ mang theo câu hỏi này để
bước viết báo cáo không lệch mục tiêu.

## Tự động theo lịch

`.github/workflows/download-and-learn.yml` chạy tay (workflow_dispatch, nhập
danh sách mã) hoặc theo lịch thứ Hai–thứ Sáu. Kho báo cáo/dữ liệu đã có được
giữ giữa các lần chạy bằng `actions/cache` để sử dụng lại thay vì tải mới
từ đầu; chạy tay mặc định không refresh, chạy theo lịch có refresh để phát
hiện báo cáo mới nhưng vẫn bỏ qua báo cáo đã có trong cache. Workflow trích
xuất, học giọng văn, tạo brief và đóng gói thành artifact; **không commit
file PDF báo cáo của bên thứ ba vào repo**. Chạy trên máy cá nhân vẫn là
đường chính vì Selenium/Chrome và cache SQLite phát huy tốt nhất ở đó.

## Nguyên tắc dữ liệu và giọng văn

- Chỉ tải tài liệu công khai, có delay, không vượt CAPTCHA/đăng nhập/paywall.
- File PDF và text toàn văn nằm trong `data/` và bị `.gitignore` loại khỏi git.
- Giá mục tiêu/khuyến nghị trích xuất là **tham chiếu đối soát**, không sao chép
  thành quan điểm nhà; không nêu tên công ty chứng khoán nguồn trên slide.
- Học giọng văn là học cách lập luận (kết luận trước, chuỗi nhân quả, mật độ
  số liệu, trình tự cấu trúc) qua chỉ số đo được và khung câu trừu tượng —
  không sao chép nguyên văn.
- **Bắt buộc:** Phần phân tích trình bày thành đoạn văn phân tích chuyên sâu có cơ sở, không sáo rỗng, insights lồng ghép tự nhiên trong nội dung — không ghi từ “insights” hay nhãn tương tự vào sản phẩm. Áp dụng cho tất cả các slide, từ trang bìa đến trang khuyến cáo (disclaimer).
- Trường nào không đọc được thì để trống và ghi vào phần thiếu dữ kiện;
  hệ thống không bịa số.

## Cấu trúc repo

| Đường dẫn | Vai trò |
|---|---|
| `src/report_intel/downloader_core.py` | Lõi tải headless tách từ file Tkinter gốc |
| `src/report_intel/extract.py` | Trích xuất thông tin/dữ liệu từ PDF/DOCX/XLSX |
| `src/report_intel/voice.py` | Đo và tổng hợp dấu vân tay giọng văn |
| `src/report_intel/brief.py` | Brief theo mã |
| `src/report_intel/cli.py` | CLI: download / extract / learn-voice / brief / pipeline + sources / crawl / crawl-all / envs |
| `src/report_intel/sources.py` | Crawl đa nguồn generic: discovery, robots, phân loại, dedup, doctor, envs |
| `legacy/report_downloader_tkinter.py` | Bản giao diện gốc, giữ nguyên |
| `config/watchlist.yaml` | Mã cần phân tích |
| `config/sources.yaml` | Registry 30 nguồn (aggregator + CTCK), seed + trạng thái xác minh |
| `config/sectors.yaml` | Từ khóa 20 ngành để lọc/gắn nhãn báo cáo ngành |
| `environments/<id>/` | Môi trường crawl riêng từng nguồn (README, run.bat/run.sh, state) |
| `docs/SOURCES.md` | Bảng nguồn đầy đủ: seed, trạng thái xác minh, access, ghi chú probe |
| `prompts/` | Prompt cho AI trích xuất, học giọng, viết và kiểm tra |
| `docs/` | Quy trình, schema dữ liệu, phương pháp học giọng văn |
| `knowledge/` | Đầu ra trích xuất/brief/giọng văn (sinh khi chạy) |
| `data/` | Báo cáo tải về + text toàn văn (không commit) |

Đọc `AGENTS.md` trước khi giao repo này cho AI làm việc.
