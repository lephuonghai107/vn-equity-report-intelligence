# Nguồn crawl báo cáo doanh nghiệp + ngành (v2, 29/12/2026)

Registry máy đọc: `config/sources.yaml`. Mỗi nguồn một môi trường
`environments/<id>/` (README, source.yaml, run.bat/run.sh, state.sqlite riêng).
Bảng này sinh từ registry; sửa registry thì cập nhật lại bảng.

Trạng thái seed: `legacy_core` = lõi CafeF/Vietstock cũ (lệnh `download` giữ nguyên);
`verified_seed` = đường dẫn đã kiểm chứng qua tìm kiếm web 29/12/2026;
`candidate_seed` = mới có trang chủ chính thức, **chưa xác minh đường dẫn research** —
discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research)
tự tìm trang listing, chạy `sources doctor` probe trước khi crawl sâu.
`login_maybe` = một phần có thể cần tài khoản: chỉ crawl phần công khai,
tuyệt đối không vượt đăng nhập/paywall/CAPTCHA.

| id | Nguồn | Loại | Seed | Trạng thái | Access | Ghi chú / cần probe |
|---|---|---|---|---|---|---|
| `cafef` | CafeF | aggregator | https://cafef.vn/du-lieu/phan-tich-bao-cao/cap-nhat-doanh-nghiep-khuyen-nghi.chn (company)<br>https://cafef.vn/du-lieu/phan-tich-bao-cao.chn (industry) | legacy_core | public | Lõi cũ (download) là đường chính cho báo cáo doanh nghiệp theo mã; seed ngành bổ sung cho crawl đa nguồn. Không đổi hành vi lõi cũ. |
| `vietstock` | Vietstock | aggregator | https://finance.vietstock.vn/bao-cao-phan-tich/phan-tich-doanh-nghiep (company) | legacy_core | public | Lõi cũ (download) là đường chính; crawl đa nguồn dùng cùng seed để lấy thêm phân loại ngành/thị trường nếu trang có liên kết. |
| `ssi` | SSI | broker | https://www.ssi.com.vn/khach-hang-ca-nhan/bao-cao-cong-ty (company) | verified_seed | public | Trang báo cáo công ty công khai; file PDF nằm trên ftp2.ssi.com.vn (Analyst_Report/Company_Note và Sector Report) nên domain này nằm trong allowed_domains. |
| `vietcap` | Vietcap | broker | https://iq.vietcap.com.vn/coverage (company)<br>https://trading.vietcap.com.vn/iq/report-detail/vi/ (company) | verified_seed | login_maybe | Vietcap IQ có thể yêu cầu đăng nhập: chỉ crawl phần công khai, tuyệt đối không vượt đăng nhập. Doctor sẽ cho biết phần nào mở công khai. |
| `mbs` | MBS | broker | https://www.mbs.com.vn/ (all) | candidate_seed | public | Đã thấy PDF công khai dạng mbs.com.vn/files/uploads/YYYY/MM/*.pdf nhưng chưa xác minh đường dẫn trang research/listing; seed trang chủ + discovery (sitemap/link từ khóa) để tự tìm, cần doctor/probe xác nhận. |
| `hsc` | HSC | broker | https://www.hsc.com.vn/vi/nghien-cuu-phan-tich-hsc (all) | verified_seed | public | Trang nghiên cứu phân tích, có liên kết 'Xem các báo cáo phân tích tại đây'; crawl theo liên kết đó trong giới hạn depth/pages. |
| `tcbs` | TCBS | broker | https://www.tcbs.com.vn/ (all) | verified_seed | login_maybe | Có trang 'Báo cáo phân tích' công khai, PDF ở wp-content/uploads/YYYY/MM/; phần TCAnalysis cần tài khoản (login_maybe) — chỉ crawl phần công khai, không vượt đăng nhập. |
| `vndirect` | VNDIRECT | broker | https://www.vndirect.com.vn/en/category/company-note (company)<br>https://www.vndirect.com.vn/en/category/industry (industry) | verified_seed | public | Category company-note đã kiểm chứng; seed category industry là candidate chưa xác minh, doctor/probe sẽ xác nhận hoặc loại bỏ. |
| `vcbs` | VCBS | broker | https://www.vietcombank.com.vn/vi-VN/KHCN/SPDV/Dau-tu/Bao-cao-phan-tich (all) | verified_seed | public | Trang báo cáo phân tích trên vietcombank.com.vn với danh mục doanh nghiệp/ngành/thị trường/phái sinh/vĩ mô. |
| `phs` | Phú Hưng Securities (PHS) | broker | https://www.phs.vn/ (all) | candidate_seed | public | Seed trang chủ candidate, chưa xác minh đường dẫn research; discovery tự tìm trang listing, doctor probe trước khi crawl sâu. |
| `bsc` | BSC | broker | https://bsc.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `vdsc` | Rồng Việt (VDSC) | broker | https://vdsc.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `kis` | KIS Việt Nam | broker | https://kisvn.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `mirae_asset` | Mirae Asset | broker | https://masvn.com/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `shs` | SHS | broker | https://shs.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `vps` | VPS | broker | https://vps.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `dnse` | DNSE | broker | https://dnse.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `fpts` | FPTS | broker | https://fpts.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `agr` | Agriseco | broker | https://agriseco.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `abs` | ABS | broker | https://abs.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `tvs` | TVS | broker | https://tvs.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `dsc` | DSC | broker | https://dsc.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `vpbs` | VPBankS (VPBS) | broker | https://vpbs.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `lpbs` | LPBank Securities (LPBS) | broker | https://lpbs.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `kafi` | Kafi | broker | https://kafi.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `acbs` | ACBS | broker | https://acbs.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `yuanta` | Yuanta Việt Nam | broker | https://yuanta.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `cts` | VietinBank Securities (CTS) | broker | https://cts.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `beta` | Beta Securities | broker | https://beta.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |
| `bms` | Bảo Minh Securities (BMS) | broker | https://bmsc.com.vn/ (all) | candidate_seed | public | Candidate: mới có trang chủ chính thức, chưa xác minh đường dẫn research. Discovery (sitemap.xml, wp-json, liên kết chứa từ khóa báo cáo/phân tích/research) tự tìm trang listing; chạy sources doctor để probe trước khi crawl. |

## Nguyên tắc crawl mọi nguồn

- Chỉ tài liệu công khai; User-Agent minh bạch
  `VN-Equity-Report-Intelligence/2.0 (research crawler; contact: repo owner)`.
- Tôn trọng robots.txt (seed bị cấm thì bỏ qua, ghi log), delay theo nguồn
  (mặc định 1,0–1,5s/request), dừng nguồn khi 429 hoặc 403 dạng rate-limit.
- Giới hạn cứng: `--max-pages`, `--max-reports`, depth BFS 2; discovery sitemap
  tối đa 5 file/200 URL, wp-json 20 mục/origin.
- File tải về kiểm magic bytes (PDF/DOCX/XLSX/DOC/XLS như lõi cũ), lưu
  `data/reports/<nguồn>/<category>/<TICKER|sector|_chung>/YYYY-MM-DD_<slug>.pdf`,
  dedup bằng `environments/<id>/state.sqlite`; PDF không commit git.
- Phân loại tự động: company/industry/market/strategy/macro/technical/other;
  lọc bằng `--category`, `--tickers`, `--sectors` (từ khóa `config/sectors.yaml`,
  20 ngành), `--keywords`; `--dry-run` chỉ liệt kê ứng viên.

## Kết quả doctor thật 29/12/2026 (máy dựng, delay 1,2s, timeout 15s, không tải PDF)

| Nguồn | Seed | Kết quả |
|---|---|---|
| cafef | cap-nhat-doanh-nghiep-khuyen-nghi.chn | HTTP 200, 0 link file, 23 link chi tiết, robots cho phép |
| cafef | phan-tich-bao-cao.chn (ngành) | HTTP 200, 0 link file, 20 link chi tiết, robots cho phép |
| vietstock | phan-tich-doanh-nghiep | HTTP 200, 2 link file, 220 link chi tiết, robots cho phép |
| vietcap | iq.vietcap.com.vn/coverage | HTTP 200 (redirect trading.vietcap.com.vn/iq/coveragecoverage), 0 link — trang JS/đăng nhập, generic_html chưa lấy được listing |
| vietcap | trading.vietcap.com.vn/iq/report-detail/vi/ | HTTP 200, 0 link |
| ssi | bao-cao-cong-ty | ReadTimeout 15s từ máy này (robots đọc được, cho phép) — chưa xác minh được listing từ máy này |
| mbs | trang chủ | ReadTimeout 15s từ máy này (robots cho phép) — candidate vẫn chưa xác minh đường research |
| hsc | nghien-cuu-phan-tich-hsc | HTTP 403 từ máy này — chưa lấy được listing, không vượt cơ chế chống truy cập |
| tcbs | trang chủ | HTTP 403 từ máy này — chưa lấy được listing |

Kết quả trên là trạng thái từ mạng máy dựng tại thời điểm probe, không suy diễn
về việc nguồn có/không có báo cáo công khai trên máy người dùng.


## Dry-run thật CafeF + Vietstock (29/12/2026)

`crawl --source cafef,vietstock --category company,industry --max-reports 20
--max-pages 10 --dry-run` từ máy dựng: CafeF 10 trang, 20 ứng viên trang chi
tiết báo cáo thật (doanh nghiệp HPG/DHC/G36/HSG/NKG/POW/REE/VPB..., ngành bán
lẻ, tiêu dùng, xây dựng-thép) nhưng chưa lộ link file trực tiếp trong HTML —
tải file CafeF vẫn đi đường lõi cũ `download` (Selenium/API). Vietstock bắt
được link PDF trực tiếp báo cáo doanh nghiệp (G36, HPG, HSG, KBC, NKG...) và
trang chi tiết báo cáo ngành (BĐS khu công nghiệp, điện, tiêu dùng bán lẻ,
xây dựng-thép). Lần chạy đầu timeout 15 giây và link điều hướng ăn ngân sách
trang; đã sửa: timeout mặc định 30 giây, thử lại seed 1 lần, bỏ discovery
sitemap cho nguồn legacy_core, ưu tiên trang chi tiết báo cáo thật, lọc link
điều hướng/tin tức/bản tiếng Anh trùng.

Tải thật Vietstock 29/12/2026 (người dùng duyệt): 15 PDF hợp lệ magic bytes,
12 MB — 9 báo cáo doanh nghiệp (G36, HPG, HSG, KBC, NKG, POW, REE, SCL, VPB)
và 6 báo cáo ngành (chứng khoán, ngân hàng, tiêu dùng-bán lẻ, xây dựng-thép,
điện, hạ tầng-xây dựng 2027) tại `data/reports/vietstock/{company,industry}/`.
Sửa trong lúc tải: thêm seed ngành Vietstock
`bao-cao-phan-tich/phan-tich-nganh`, hàng đợi ưu tiên ngành trước doanh nghiệp,
dedup nhận cả trạng thái skipped_cached.
