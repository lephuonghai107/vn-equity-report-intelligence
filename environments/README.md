# Môi trường crawl theo nguồn

Mỗi nguồn một môi trường độc lập `environments/<id>/`: README riêng, `source.yaml`,
`run.bat`/`run.sh` chạy riêng nguồn, `state.sqlite` dedup riêng và metadata riêng.
Registry gốc: `config/sources.yaml`; sửa registry rồi chạy
`python -m report_intel.cli envs init` để tái tạo/sinh bổ sung (không xóa state cũ).

Nguyên tắc chung: chỉ tài liệu công khai, tôn trọng robots.txt + delay, dừng nguồn khi
429/403 dạng rate-limit, không vượt đăng nhập/paywall/CAPTCHA. Nguồn `candidate_seed`
chưa xác minh đường dẫn research: chạy `sources doctor` probe trước khi crawl sâu.

| id | Nguồn | Loại | Trạng thái seed | Access | Category |
|---|---|---|---|---|---|
| `cafef` | CafeF | aggregator | legacy_core | public | company, industry, market, strategy, macro |
| `vietstock` | Vietstock | aggregator | legacy_core | public | company, industry, market, strategy, macro |
| `ssi` | SSI | broker | verified_seed | public | company, industry, market, strategy, macro |
| `vietcap` | Vietcap | broker | verified_seed | login_maybe | company, industry, market, strategy, macro |
| `mbs` | MBS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `hsc` | HSC | broker | verified_seed | public | company, industry, market, strategy, macro |
| `tcbs` | TCBS | broker | verified_seed | login_maybe | company, industry, market, strategy, macro |
| `vndirect` | VNDIRECT | broker | verified_seed | public | company, industry, market, strategy, macro |
| `vcbs` | VCBS | broker | verified_seed | public | company, industry, market, strategy, macro |
| `phs` | Phú Hưng Securities (PHS) | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `bsc` | BSC | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `vdsc` | Rồng Việt (VDSC) | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `kis` | KIS Việt Nam | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `mirae_asset` | Mirae Asset | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `shs` | SHS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `vps` | VPS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `dnse` | DNSE | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `fpts` | FPTS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `agr` | Agriseco | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `abs` | ABS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `tvs` | TVS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `dsc` | DSC | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `vpbs` | VPBankS (VPBS) | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `lpbs` | LPBank Securities (LPBS) | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `kafi` | Kafi | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `acbs` | ACBS | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `yuanta` | Yuanta Việt Nam | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `cts` | VietinBank Securities (CTS) | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `beta` | Beta Securities | broker | candidate_seed | public | company, industry, market, strategy, macro |
| `bms` | Bảo Minh Securities (BMS) | broker | candidate_seed | public | company, industry, market, strategy, macro |

Lệnh tổng: `sources list`, `sources doctor [--source a,b]`,
`crawl --source a,b [--category company,industry] [--tickers DHC,BCM] [--dry-run]`,
`crawl-all` (mọi nguồn enabled, tuần tự, nguồn lỗi không dừng nguồn khác).
